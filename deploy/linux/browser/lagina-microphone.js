// The AudioContext is set to 16 kHz. Send 20 ms of mono, little-endian PCM at a time.
class LaginaMicrophone extends AudioWorkletProcessor {
    bytes = new Uint8Array(640);
    samples = new DataView(this.bytes.buffer);
    offset = 0;

    process(inputs) {
        const channel = inputs[0]?.[0];
        if (!channel) return true;
        for (const sample of channel) {
            const clipped = Math.max(-1, Math.min(1, sample));
            this.samples.setInt16(this.offset, clipped * (clipped < 0 ? 32768 : 32767), true);
            this.offset += 2;
            if (this.offset === this.bytes.length) {
                this.port.postMessage(this.bytes);
                this.offset = 0;
            }
        }
        return true;
    }
}

registerProcessor('lagina-microphone', LaginaMicrophone);
