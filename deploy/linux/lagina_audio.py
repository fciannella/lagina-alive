"""Route the Unreal speaker mix and opted-in browser microphone."""

import base64
import binascii
from contextlib import ExitStack
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import threading
import time

import ovstream


VOICE_KEYS = ("OPENROUTER_API_KEY", "ASSEMBLYAI_API_KEY", "DEEPGRAM_API_KEY", "CARTESIA_API_KEY")
SPEAKER_SINK = "LaginaPlayback"
MIC_SINK = "LaginaMicrophone"
SPEAKER_RATE = 48000
MIC_RATE = 16000
MIC_PACKET_BYTES = MIC_RATE // 50 * 2


def voice_secrets():
    secret_file = Path(os.environ.get("NVCF_SECRETS_FILE", "/var/secrets/secrets.json"))
    env = {key: value for key in VOICE_KEYS if (value := os.environ.get(key, "").strip())}
    if secret_file.is_file():
        secrets = json.loads(secret_file.read_text())
        if isinstance(secrets, dict):
            return env | {
                key: value for key in VOICE_KEYS
                if isinstance(secrets.get(key), str) and (value := secrets[key].strip())
            }
    return env | {
        key: value for key in VOICE_KEYS
        if (path := secret_file.parent / key).is_file() and (value := path.read_text().strip())
    }


def stop_process(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


class LaginaAudio:
    def __init__(self, path):
        self.path = path
        self.processes = ExitStack()
        self.env = os.environ | {
            "XDG_CONFIG_HOME": str(path),
            "PULSE_RUNTIME_PATH": str(path),
            "PULSE_SERVER": f"unix:{path / 'native'}",
            "PULSE_SINK": SPEAKER_SINK,
            "PULSE_SOURCE": f"{MIC_SINK}.monitor",
            "SDL_AUDIODRIVER": "pulseaudio",
            "SDL_AUDIO_INCLUDE_MONITORS": "1",
        }
        self.microphone = None
        self.capture_thread = None

    def start_process(self, args, **kwargs):
        process = subprocess.Popen(args, **kwargs)
        self.processes.callback(stop_process, process)
        return process

    def start(self, secrets):
        self.path.mkdir(mode=0o700, exist_ok=True)
        pulse = self.start_process([
            "pulseaudio", "-n", "--daemonize=no", "--exit-idle-time=-1",
            "--use-pid-file=no", "--log-target=stderr",
            "-L", f"module-native-protocol-unix socket={self.path / 'native'}",
            "-L", f"module-null-sink sink_name={SPEAKER_SINK} rate={SPEAKER_RATE} channels=2",
            "-L", f"module-null-sink sink_name={MIC_SINK} rate={MIC_RATE} channels=1",
        ], env=self.env)
        self.wait_for(pulse, lambda: (self.path / "native").is_socket(), "PulseAudio")
        for kind, name in (("sink", SPEAKER_SINK), ("source", f"{MIC_SINK}.monitor")):
            subprocess.run(["pactl", f"set-default-{kind}", name], env=self.env,
                           check=True, timeout=5)

        # The guest sees a separate virtual microphone. Its monitor never carries
        # the Unreal speaker mix, so narration does not feed back into recognition.
        self.microphone = self.start_process([
            "pacat", "--playback", "--raw", f"--device={MIC_SINK}", "--format=s16le",
            f"--rate={MIC_RATE}", "--channels=1", "--latency-msec=40",
        ], env=self.env, stdin=subprocess.PIPE)
        os.set_blocking(self.microphone.stdin.fileno(), False)
        self.bot = self.start_process([
            "/opt/lagina-voice/venv/bin/python", "tour.py", "-t", "websocket",
            "--host", "localhost", "--port", "7861",
        ], cwd="/opt/lagina-voice/bot", env=self.env | secrets)
        self.wait_for(self.bot, self.bot_listening, "Lagina guide")
        print("Lagina voice services ready", flush=True)

    @staticmethod
    def bot_listening():
        try:
            with socket.create_connection(("127.0.0.1", 7861), timeout=0.25):
                return True
        except OSError:
            return False

    @staticmethod
    def wait_for(process, ready, service):
        deadline = time.monotonic() + 30
        while process.poll() is None and time.monotonic() < deadline:
            if ready():
                return
            time.sleep(0.1)
        raise RuntimeError(f"{service} failed to start")

    def start_capture(self, bridge):
        recording = self.start_process([
            "parec", "--raw", f"--device={SPEAKER_SINK}.monitor", "--format=s16le",
            f"--rate={SPEAKER_RATE}", "--channels=2", "--latency-msec=40",
        ], env=self.env, stdout=subprocess.PIPE)

        def capture():
            frame_bytes = SPEAKER_RATE // 100 * struct.calcsize("<hh")
            while not bridge.stopping.is_set():
                data = recording.stdout.read(frame_bytes)
                if len(data) != frame_bytes:
                    break
                if bridge.connected.is_set():
                    frame = ovstream.AudioFrame.from_bytes(data, channels=2, sample_rate=SPEAKER_RATE)
                    try:
                        bridge.stream.stream_audio(frame)
                    except ovstream.OvstreamError:
                        if bridge.connected.is_set():
                            print("Lagina could not send an audio frame", flush=True)
                            break

        self.capture_thread = threading.Thread(target=capture, daemon=True)
        self.capture_thread.start()

    @property
    def ready(self):
        return self.bot.poll() is None and self.microphone.poll() is None

    def on_microphone(self, payload):
        try:
            if not isinstance(payload, dict) or not isinstance(payload.get("pcm"), str):
                return
            samples = base64.b64decode(payload["pcm"], validate=True)
            if len(samples) == MIC_PACKET_BYTES:
                os.write(self.microphone.stdin.fileno(), samples)
        except (ValueError, binascii.Error, BlockingIOError, BrokenPipeError):
            # Audio has a useful lifetime of one packet. Drop it during backpressure.
            return

    def close(self):
        self.processes.close()
        if self.capture_thread:
            self.capture_thread.join(timeout=5)
