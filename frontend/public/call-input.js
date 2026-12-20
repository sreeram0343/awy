// Keep microphone audio local until a voiced utterance ends. No monitor output.
class CallInput extends AudioWorkletProcessor {
  constructor() {
    super();
    this.pre = Math.ceil(sampleRate * 0.20);
    this.samples = new Int16Array(Math.ceil(sampleRate * 20));
    this.cursor = this.hold = this.voiced = this.quiet = 0;
    this.active = false;
    this.noise = 0.002;
  }

  process(inputs) {
    const frame = inputs[0][0];
    if (!frame) return true;
    let power = 0;
    for (const sample of frame) {
      power += sample * sample;
      this.samples[this.cursor++] = Math.round(Math.max(-1, Math.min(1, sample)) * 32767);
    }
    const level = Math.sqrt(power / frame.length);
    const loud = level > Math.max(0.009, this.noise * 3.5);
    if (!this.active) {
      if (!loud) this.noise += (level - this.noise) * 0.015;
      this.hold = Math.max(0, this.hold + (loud ? 1 : -0.5) * frame.length);
      if (this.hold >= sampleRate * 0.055) {
        this.active = true;
        this.port.postMessage("start");
      } else if (this.cursor >= this.pre * 2) {
        this.samples.copyWithin(0, this.cursor - this.pre, this.cursor);
        this.cursor = this.pre;
      }
    }
    if (this.active) {
      this.quiet = loud ? 0 : this.quiet + frame.length;
      if (loud) this.voiced += frame.length;
      if (this.quiet >= sampleRate * 0.48 || this.cursor + frame.length >= this.samples.length) {
        const clip = this.samples.slice(0, this.voiced >= sampleRate * 0.055 ? this.cursor : 0);
        this.port.postMessage(clip, [clip.buffer]);
        this.cursor = this.hold = this.voiced = this.quiet = 0;
        this.active = false;
      }
    }
    return true;
  }
}
registerProcessor("awy-call-input", CallInput);
