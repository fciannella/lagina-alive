import { AppStreamer, EventAction, EventStatus, LogLevel, StreamType } from '@nvidia/ov-web-rtc';
import type { DirectConfig } from '@nvidia/ov-web-rtc';
import { LaginaVoice } from './lagina-voice';
import './player.css';

const welcome = document.querySelector<HTMLElement>('#welcome')!;
const stream = document.querySelector<HTMLElement>('#stream')!;
const status = document.querySelector<HTMLElement>('#connection-status')!;
const connect = document.querySelector<HTMLButtonElement>('#connect')!;
const viewport = document.querySelector<HTMLElement>('#viewport')!;
const video = document.querySelector<HTMLVideoElement>('#remote-video')!;
const controls = document.querySelector<HTMLElement>('#voice-controls')!;
const navigationHint = document.querySelector<HTMLElement>('#navigation-hint')!;
const resume = document.querySelector<HTMLButtonElement>('#resume-navigation')!;
const microphone = document.querySelector<HTMLButtonElement>('#voice-toggle')!;
const voice = new LaginaVoice(
    video,
    document.querySelector<HTMLAudioElement>('#remote-audio')!,
    microphone,
    document.querySelector<HTMLElement>('#voice-status')!,
);

let navigating = false;
let pointerLocked = false;
const pressedKeys = new Map<string, KeyboardEvent>();

function resumeNavigation() {
    if (stream.hidden) return;
    navigating = true;
    viewport.toggleAttribute('data-navigating', true);
    resume.hidden = true;
    navigationHint.hidden = false;
    video.focus({ preventScroll: true });
}

function releaseNavigation(focusControls = false) {
    if (!navigating) return;

    // Release movement keys on the remote side before suppressing game input.
    for (const { key, code, location } of pressedKeys.values()) {
        video.dispatchEvent(new KeyboardEvent('keyup', { key, code, location, bubbles: true }));
    }
    pressedKeys.clear();
    navigating = false;
    viewport.toggleAttribute('data-navigating', false);
    resume.hidden = false;
    navigationHint.hidden = true;
    if (viewport.contains(document.pointerLockElement)) document.exitPointerLock();
    if (focusControls) (microphone.hidden || microphone.disabled ? resume : microphone).focus();
}

function showReconnect(message: string) {
    releaseNavigation();
    voice.stop();
    stream.hidden = true;
    welcome.hidden = false;
    status.textContent = message;
    connect.textContent = 'Reconnect';
    connect.disabled = false;
}

connect.addEventListener('click', async () => {
    if (connect.textContent === 'Reconnect') {
        window.location.reload();
        return;
    }

    connect.disabled = true;
    status.textContent = 'Connecting to Lagina…';
    const secure = window.location.protocol === 'https:';
    const config: DirectConfig = {
        videoElementId: 'remote-video',
        audioElementId: 'remote-audio',
        signalingServer: window.location.hostname,
        signalingPort: Number(window.location.port || (secure ? 443 : 80)),
        backendUrl: new URL('/sign_in', window.location.href).href,
        forceWSS: secure,
        newSession: false,
        width: 1280,
        height: 720,
        fps: 30,
        onStart: event => {
            if (event.action !== EventAction.START) return;
            if (event.status === EventStatus.SUCCESS) {
                stream.hidden = false;
                welcome.hidden = true;
                resumeNavigation();
                video.requestVideoFrameCallback(() => voice.requestStatus());
            } else if (event.status === EventStatus.ERROR) {
                showReconnect('Could not connect to the stream.');
            }
        },
        onCustomEvent: (message: unknown) => voice.onMessage(message),
        onStop: () => showReconnect('The stream ended.'),
    };

    try {
        await AppStreamer.connect({ streamSource: StreamType.NVCF, logLevel: LogLevel.ERROR, streamConfig: config });
    } catch {
        showReconnect('Could not connect to the stream.');
    }
});

// The streaming SDK handles keys on document. Intercept them before its listeners
// while the browser controls have focus, keeping native button activation intact.
document.addEventListener('keydown', event => {
    if (stream.hidden) return;
    if (navigating && event.key === 'Escape') {
        event.preventDefault();
        event.stopImmediatePropagation();
        releaseNavigation(true);
    } else if (!navigating || (event.repeat && !pressedKeys.has(event.code))) {
        event.stopImmediatePropagation();
    } else {
        pressedKeys.set(event.code, event);
    }
}, true);
document.addEventListener('keyup', event => {
    if (stream.hidden) return;
    if (!pressedKeys.delete(event.code)) event.stopImmediatePropagation();
}, true);

// Escape can unlock the pointer at the browser level without a key event.
document.addEventListener('pointerlockchange', () => {
    const locked = viewport.contains(document.pointerLockElement);
    if (pointerLocked && !locked) releaseNavigation(true);
    pointerLocked = locked;
});

for (const type of ['pointermove', 'mousemove', 'wheel']) {
    viewport.addEventListener(type, event => {
        if (!navigating) event.stopImmediatePropagation();
    }, true);
}
video.addEventListener('pointerdown', resumeNavigation, true);
resume.addEventListener('click', resumeNavigation);
controls.addEventListener('focusin', () => releaseNavigation());
window.addEventListener('blur', () => releaseNavigation());
window.addEventListener('pagehide', () => voice.stop());
