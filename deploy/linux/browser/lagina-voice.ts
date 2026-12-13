import { AppStreamer } from '@nvidia/ov-web-rtc';

export class LaginaVoice {
    private media?: MediaStream;
    private context?: AudioContext;
    private generation = 0;
    private statusTimer?: number;

    constructor(
        private readonly video: HTMLVideoElement,
        private readonly audio: HTMLAudioElement,
        private readonly button: HTMLButtonElement,
        private readonly status: HTMLElement,
    ) {
        this.button.addEventListener('click', () => void this.toggleMicrophone());
    }

    requestStatus() {
        window.clearTimeout(this.statusTimer);
        let attempts = 0;
        const send = () => {
            if (++attempts < 5) this.statusTimer = window.setTimeout(send, 1000);
            void AppStreamer.sendMessage({ event_type: 'lagina.voice.status', payload: {} });
        };
        send();
    }

    onMessage(message: unknown) {
        if (typeof message !== 'object' || !message || !('event_type' in message)
            || message.event_type !== 'lagina.voice.status' || !('payload' in message)) return;
        window.clearTimeout(this.statusTimer);
        const ready = (message.payload as { ready?: boolean } | null)?.ready === true;
        this.button.hidden = !ready;
        this.status.textContent = ready ? '' : 'Guide audio unavailable';
    }

    stop() {
        ++this.generation;
        window.clearTimeout(this.statusTimer);
        this.media?.getTracks().forEach(track => track.stop());
        this.media = undefined;
        void this.context?.close().catch(() => undefined);
        this.context = undefined;
        this.button.textContent = 'Enable guide audio and microphone';
        this.button.setAttribute('aria-pressed', 'false');
    }

    private async toggleMicrophone() {
        if (this.media) {
            this.stop();
            this.status.textContent = 'Microphone off';
            return;
        }

        const generation = ++this.generation;
        this.button.disabled = true;
        // The SDK can deliver the remote audio track with video or on its own element.
        for (const player of [this.video, this.audio]) {
            player.muted = false;
            void player.play().catch(() => undefined);
        }
        try {
            const context = new AudioContext({ sampleRate: 16000 });
            this.context = context;
            // Resume in the click handler to satisfy the browser's playback policy.
            await context.resume();
            const media = await navigator.mediaDevices.getUserMedia({
                audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
            });
            if (generation !== this.generation) {
                media.getTracks().forEach(track => track.stop());
                return;
            }
            this.media = media;
            await context.audioWorklet.addModule(new URL('./lagina-microphone.js', import.meta.url));
            if (generation !== this.generation) return;
            const capture = new AudioWorkletNode(context, 'lagina-microphone');
            capture.port.onmessage = (event: MessageEvent<Uint8Array>) => {
                if (generation !== this.generation) return;
                const pcm = btoa(String.fromCharCode(...event.data));
                void AppStreamer.sendMessage({ event_type: 'lagina.voice.mic', payload: { pcm } });
            };
            context.createMediaStreamSource(media).connect(capture).connect(context.destination);
            this.button.textContent = 'Turn microphone off';
            this.button.setAttribute('aria-pressed', 'true');
            this.status.textContent = 'Try saying “Start the guided tour.”';
        } catch (error) {
            if (generation !== this.generation) return;
            this.stop();
            this.status.textContent = error instanceof DOMException && error.name === 'NotAllowedError'
                ? 'Microphone permission declined. Guide audio is on.'
                : 'Microphone unavailable. Guide audio is on.';
        } finally {
            this.button.disabled = false;
        }
    }
}
