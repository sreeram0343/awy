// ElevenLabs pcm_24000 is mono signed little-endian, with no container header.
export class CallAudio {
  private context = new AudioContext({ latencyHint: "interactive" });
  private sources = new Set<AudioBufferSourceNode>();
  private next = 0;
  private carry: number | undefined;

  resume() { return this.context.resume(); }
  get playing() { return this.sources.size > 0; }

  enqueue(encoded: string, drained: () => void) {
    const bytes = atob(encoded);
    const offset = this.carry === undefined ? 0 : 1;
    const length = Math.floor((bytes.length + offset) / 2);
    if (!length) {
      if (bytes.length) this.carry = bytes.charCodeAt(0);
      return;
    }
    const ctx = this.context;
    const buffer = ctx.createBuffer(1, length, 24000);
    const samples = buffer.getChannelData(0);
    for (let i = 0; i < length; i++) {
      const pos = 2 * i - offset;
      const low = pos < 0 ? this.carry! : bytes.charCodeAt(pos);
      const value = low | (bytes.charCodeAt(pos + 1) << 8);
      samples[i] = (value >= 32768 ? value - 65536 : value) / 32768;
    }
    this.carry = (bytes.length + offset) % 2 ? bytes.charCodeAt(bytes.length - 1) : undefined;
    const source = ctx.createBufferSource();
    source.buffer = buffer;
    source.connect(ctx.destination);
    source.onended = () => {
      source.disconnect();
      if (this.sources.delete(source) && !this.playing) drained();
    };
    this.sources.add(source);
    const start = this.next > ctx.currentTime ? this.next : ctx.currentTime + 0.035;
    source.start(start);
    this.next = start + buffer.duration;
  }

  stop() {
    for (const source of this.sources) {
      source.onended = null;
      source.stop();
      source.disconnect();
    }
    this.sources.clear();
    this.next = 0;
    this.carry = undefined;
  }

  close() {
    this.stop();
    void this.context.close();
  }
}
