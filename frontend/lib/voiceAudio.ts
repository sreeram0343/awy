// ElevenLabs pcm_24000 is mono signed little-endian, with no container header.
export class CallAudio {
  private context = new AudioContext({ latencyHint: "interactive" });
  private analyser: AnalyserNode;
  private levelBuffer: Uint8Array<ArrayBuffer>;
  private sources = new Set<AudioBufferSourceNode>();
  private next = 0;
  private carry: number | undefined;

  constructor() {
    this.analyser = this.context.createAnalyser();
    this.analyser.fftSize = 128;
    this.levelBuffer = new Uint8Array(new ArrayBuffer(this.analyser.fftSize));
  }

  resume() { return this.context.resume(); }
  async capture(stream: MediaStream, onStart: () => void, onClip: (wav: string) => void) {
    const ctx = this.context;
    await ctx.audioWorklet.addModule("/call-input.js");
    const input = ctx.createMediaStreamSource(stream);
    const node = new AudioWorkletNode(ctx, "awy-call-input", { numberOfOutputs: 0 });
    node.port.onmessage = ({data}) => {
      if (data === "start") onStart();
      else onClip(data.length ? encodeWav(data, ctx.sampleRate) : "");
    };
    input.connect(node);
    input.connect(this.analyser);
    return () => { input.disconnect(); node.port.close(); };
  }
  get playing() { return this.sources.size > 0; }

  getLevel(): number {
    this.analyser.getByteTimeDomainData(this.levelBuffer);
    let sum = 0;
    for (let i = 0; i < this.levelBuffer.length; i++) {
      const normalized = (this.levelBuffer[i] - 128) / 128;
      sum += normalized * normalized;
    }
    const rms = Math.sqrt(sum / this.levelBuffer.length);
    return Math.min(1, rms * 3.2);
  }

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
    source.connect(this.analyser);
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

function encodeWav(samples: Int16Array, rate: number) {
  const bytes = new Uint8Array(44 + samples.byteLength);
  const view = new DataView(bytes.buffer);
  const ascii = new TextEncoder();
  bytes.set(ascii.encode("RIFF"));
  view.setUint32(4, bytes.length - 8, true);
  bytes.set(ascii.encode("WAVEfmt "), 8);
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, rate, true);
  view.setUint32(28, rate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  bytes.set(ascii.encode("data"), 36);
  view.setUint32(40, samples.byteLength, true);
  new Int16Array(bytes.buffer, 44).set(samples);
  let binary = "";
  for (let i = 0; i < bytes.length; i += 8192)
    binary += String.fromCharCode(...bytes.subarray(i, i + 8192));
  return btoa(binary);
}
