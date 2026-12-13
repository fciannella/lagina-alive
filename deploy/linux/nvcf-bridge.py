#!/usr/bin/env python3
"""Run the Lagina renderer and publish its frames through NVIDIA ovstream."""

import ctypes
import fcntl
import json
import mmap
import os
from pathlib import Path
import signal
import socket
import struct
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import ovstream

from lagina_audio import LaginaAudio, stop_process, voice_secrets


BRIDGE_DIR = Path("/tmp/lagina-cloud")
RENDERER = "/opt/lagina/PipecatRoom/Binaries/Linux/PipecatRoom"
FRAME_HEADER = struct.Struct("<IIQ")
INPUT_PACKET = struct.Struct("<iii")
FRAME_RATE = 30


def configure_ice(stream, data):
    servers = []
    if data.get("stunIp"):
        host = data["stunIp"]
        if ":" in host:
            host = f"[{host}]"
        servers.append(ovstream.WebRTCIceServer(
            urls=f"stun:{host}:{int(data['stunPort'])}",
            username=data.get("username") or "",
            credential=data.get("password") or "",
        ))

    turn = data.get("turnDetails") or {}
    if not isinstance(turn, dict):
        raise ValueError("Invalid TURN settings")
    if turn.get("uris"):
        servers.append(ovstream.WebRTCIceServer(
            urls=",".join(turn["uris"]),
            username=turn["username"],
            credential=turn["password"],
            turn_type=ovstream.WebRTCTurnType[turn.get("relayLocation") or "CSP"],
        ))
    policy = ovstream.WebRTCTransportPolicy[turn.get("transportPolicy") or "ALL"]
    stream.set_webrtc_ice_servers(servers, transport_policy=policy)


class ControlRequest(BaseHTTPRequestHandler):
    def log_message(self, _format, *_args):
        pass

    def reply(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        endpoint = urlsplit(self.path).path
        if endpoint == "/v1/streaming/startup":
            self.reply(200, {"statusMessage": "Startup endpoint OK"})
        elif endpoint == "/v1/streaming/ready":
            ready = self.server.bridge.is_ready()
            self.reply(200 if ready else 503, {
                "statusMessage": "Ready for connection" if ready else "Waiting for Unreal frames",
            })
        else:
            self.reply(404, {})

    def do_POST(self):
        endpoint = urlsplit(self.path).path
        if endpoint == "/v1/streaming/creds":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 16384:
                    raise ValueError("Invalid content length")
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict) or not (body.get("stunIp") or body.get("turnDetails")):
                    raise ValueError("Missing ICE servers")
                configure_ice(self.server.bridge.stream, body)
            except (ValueError, TypeError, KeyError, ovstream.OvstreamError) as error:
                print(f"NVCF ICE settings rejected ({type(error).__name__})", flush=True)
                self.reply(400, {"success": False, "errorMessage": "Invalid ICE configuration"})
                return
            print("Applied NVCF ICE settings", flush=True)
            self.reply(200, {"success": True, "errorMessage": None})
        elif endpoint == "/v1/streaming/endsession":
            self.reply(200, {"sessionStatus": "COMPLETE"})
            self.server.bridge.stopping.set()
        else:
            self.reply(404, {})


class LaginaBridge:
    def __init__(self, stream, input_socket, width, height):
        self.stream = stream
        self.input_socket = input_socket
        self.width = width
        self.height = height
        self.previous_pointer = None
        self.last_frame = 0.0
        self.connected = threading.Event()
        self.stopping = threading.Event()

    def is_ready(self):
        return not self.stopping.is_set() and time.monotonic() - self.last_frame < 5

    def send_input(self, kind, first=0, second=0):
        try:
            self.input_socket.sendto(INPUT_PACKET.pack(kind, first, second), str(BRIDGE_DIR / "input.sock"))
        except (BlockingIOError, ConnectionRefusedError, FileNotFoundError):
            pass

    def on_connection(self, connected):
        print("NVCF browser connected" if connected else "NVCF browser disconnected", flush=True)
        self.previous_pointer = None
        self.send_input(3)
        if connected:
            self.connected.set()
        else:
            self.connected.clear()

    def on_input(self, event):
        if event.keyboard is not None:
            key = event.keyboard
            self.send_input(0, key.key_code, int(key.key_state))
        elif event.mouse is not None:
            mouse = event.mouse
            if mouse.type == ovstream.MouseEventType.BUTTON:
                self.send_input(1, mouse.data, int(mouse.button_state))
            elif mouse.type == ovstream.MouseEventType.MOVE:
                if mouse.data > 0 and mouse.data2 > 0:
                    pointer = (mouse.x * self.width // mouse.data, mouse.y * self.height // mouse.data2)
                    if self.previous_pointer is not None:
                        self.send_input(2, pointer[0] - self.previous_pointer[0], pointer[1] - self.previous_pointer[1])
                    self.previous_pointer = pointer
                else:
                    self.send_input(2, mouse.x, mouse.y)

    def run(self, frame_file, pixels, game):
        cuda_library = Path(ovstream.__file__).parent / "libcudart.so.12"
        cuda = ctypes.CDLL(str(cuda_library))
        cuda.cudaMalloc.argtypes = (ctypes.POINTER(ctypes.c_void_p), ctypes.c_size_t)
        cuda.cudaMemcpy.argtypes = (ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int)
        cuda.cudaFree.argtypes = (ctypes.c_void_p,)
        device = ctypes.c_void_p()
        frame_bytes = self.width * self.height * 4
        if cuda.cudaMalloc(ctypes.byref(device), frame_bytes) != 0:
            raise RuntimeError("Failed to allocate Lagina's CUDA encoder buffer")

        try:
            address = ctypes.addressof(ctypes.c_ubyte.from_buffer(pixels, FRAME_HEADER.size))
            frame = ovstream.VideoFrame(device.value, self.width, self.height, pitch_bytes=self.width * 4)
            previous_sequence = 0
            uploaded_frame = False
            while not self.stopping.is_set() and game.poll() is None:
                try:
                    fcntl.flock(frame_file, fcntl.LOCK_SH | fcntl.LOCK_NB)
                except BlockingIOError:
                    self.stopping.wait(1 / FRAME_RATE)
                    continue
                try:
                    width, height, sequence = FRAME_HEADER.unpack_from(pixels)
                    if sequence != previous_sequence and (width, height) == (self.width, self.height):
                        if not previous_sequence:
                            print(f"Lagina frames ready at {width}x{height}", flush=True)
                        if self.connected.is_set():
                            cuda_memcpy_host_to_device = 1
                            if cuda.cudaMemcpy(device, address, frame_bytes, cuda_memcpy_host_to_device) != 0:
                                raise RuntimeError("Failed to upload an Unreal frame to the encoder")
                            uploaded_frame = True
                        previous_sequence = sequence
                        self.last_frame = time.monotonic()
                finally:
                    fcntl.flock(frame_file, fcntl.LOCK_UN)
                if uploaded_frame and self.connected.is_set():
                    try:
                        self.stream.stream_video(frame)
                    except ovstream.OvstreamError:
                        if self.connected.is_set():
                            raise
                self.stopping.wait(1 / FRAME_RATE)
        finally:
            cuda.cudaFree(device)


def main():
    width = int(os.environ.get("LAGINA_WIDTH", "1280"))
    height = int(os.environ.get("LAGINA_HEIGHT", "720"))
    if width % 2 or height % 2 or not (320 <= width <= 3840 and 240 <= height <= 2160):
        raise ValueError("Lagina dimensions must be even and within 320x240 to 3840x2160")

    BRIDGE_DIR.mkdir(mode=0o700, exist_ok=True)
    (BRIDGE_DIR / "input.sock").unlink(missing_ok=True)
    frame_size = FRAME_HEADER.size + width * height * 4
    audio = None
    ovstream.initialize()
    try:
        try:
            secrets = voice_secrets()
            if secrets.get("OPENROUTER_API_KEY"):
                audio = LaginaAudio(BRIDGE_DIR / "audio")
                audio.start(secrets)
            else:
                print("Lagina voice unavailable: OPENROUTER_API_KEY is missing", flush=True)
        except RuntimeError as error:
            print(f"Lagina voice startup failed: {error}", flush=True)
            if audio:
                audio.close()
                audio = None
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            print(f"Lagina voice startup failed ({type(error).__name__})", flush=True)
            if audio:
                audio.close()
                audio = None

        with (
            open(BRIDGE_DIR / "frame.bgra", "w+b") as frame_file,
            socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM | socket.SOCK_NONBLOCK) as input_socket,
            ovstream.Server(ovstream.ServerType.WEBRTC) as stream,
        ):
            frame_file.truncate(frame_size)
            bridge = LaginaBridge(stream, input_socket, width, height)
            signal.signal(signal.SIGTERM, lambda *_: bridge.stopping.set())
            signal.signal(signal.SIGINT, lambda *_: bridge.stopping.set())
            stream.on_connection = bridge.on_connection
            stream.on_input = bridge.on_input
            def on_app_message(raw):
                if len(raw) > 1500 or bridge.stopping.is_set():
                    return
                try:
                    message = json.loads(raw)
                    if not isinstance(message, dict):
                        return
                    kind = message.get("event_type")
                    if kind == "lagina.voice.status":
                        stream.send_app_message(json.dumps({
                            "event_type": kind, "payload": {"ready": bool(audio and audio.ready)},
                        }))
                    elif kind == "lagina.voice.mic" and audio and bridge.connected.is_set():
                        audio.on_microphone(message.get("payload"))
                except (ValueError, ovstream.OvstreamError):
                    pass

            stream.on_app_message = on_app_message
            stream.start(ovstream.ServerConfig(
                width=width, height=height, target_fps=FRAME_RATE,
                webrtc_signal_port=49100, stream_port=47998,
            ))
            with ThreadingHTTPServer(("0.0.0.0", 8011), ControlRequest) as control:
                control.bridge = bridge
                control_thread = threading.Thread(target=control.serve_forever, daemon=True)
                control_thread.start()
                args = [
                    RENDERER, "PipecatRoom", "-Lagina", "-PipecatNoLogo",
                    "-LaginaCloudStream", "-RenderOffscreen", "-ForceRes", "-Windowed",
                    f"-ResX={width}", f"-ResY={height}", "-Unattended", "-StdOut", "-FullStdOutLogOutput",
                    # ovstream owns encoding. Keep Unreal's CUDA loader out of the renderer process.
                    "-DisablePlugins=PixelStreaming2,NVCodecs",
                    "-ini:Engine:[/Script/Engine.RendererSettings]:r.DefaultBackBufferPixelFormat=0",
                ]
                if not audio:
                    args.append("-LaginaNoVoice")
                game = subprocess.Popen(args, env=audio.env if audio else None)
                try:
                    if audio:
                        audio.start_capture(bridge)
                    with mmap.mmap(frame_file.fileno(), frame_size) as pixels:
                        bridge.run(frame_file, pixels, game)
                    if not bridge.stopping.is_set():
                        raise SystemExit(game.returncode or 1)
                finally:
                    bridge.stopping.set()
                    if audio:
                        audio.close()
                        audio = None
                    control.shutdown()
                    stop_process(game)
    finally:
        if audio:
            audio.close()
        ovstream.shutdown()


if __name__ == "__main__":
    main()
