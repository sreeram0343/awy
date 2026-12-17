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
  get playing() { return this.sources.size > 0; }

  getLevel(): number {
    if (!this.playing) return 0;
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

export function stopBrowserSpeech(): void {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
  try {
    window.speechSynthesis.cancel();
  } catch {
    // Ignore synthesis cancel errors in restricted environments
  }
}

export function isBrowserSpeechSpeaking(): boolean {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return false;
  try {
    return Boolean(window.speechSynthesis.speaking);
  } catch {
    return false;
  }
}

/**
 * Speak text using the browser's Web Speech Synthesis when ElevenLabs audio
 * is unavailable or unconfigured, choosing the most natural matching voice.
 */
export function speakWithBrowserVoice(
  text: string,
  language: "en" | "ml",
  callbacks?: { onStart?: () => void; onEnd?: () => void; onError?: () => void }
): boolean {
  if (typeof window === "undefined" || !("speechSynthesis" in window) || !text.trim()) {
    return false;
  }
  try {
    window.speechSynthesis.cancel();
    const cleaned = text.replace(/\[\d+\]/g, "").replace(/\s+/g, " ").trim();
    const utterance = new SpeechSynthesisUtterance(cleaned);
    const targetPrefix = language === "ml" ? "ml" : "en";
    const voices = window.speechSynthesis.getVoices();
    const preferred =
      voices.find(
        (v) =>
          v.lang.toLowerCase().startsWith(targetPrefix) &&
          /natural|neural|google|microsoft|rishi|heera|neerja/i.test(v.name)
      ) ||
      voices.find((v) => v.lang.toLowerCase() === (language === "ml" ? "ml-in" : "en-in")) ||
      voices.find((v) => v.lang.toLowerCase().startsWith(targetPrefix));
    if (preferred) {
      utterance.voice = preferred;
      utterance.lang = preferred.lang;
    } else {
      utterance.lang = language === "ml" ? "ml-IN" : "en-IN";
    }
    utterance.rate = 1.0;
    utterance.pitch = 1.0;
    utterance.onstart = () => callbacks?.onStart?.();
    utterance.onend = () => callbacks?.onEnd?.();
    utterance.onerror = () => callbacks?.onError?.();
    window.speechSynthesis.speak(utterance);
    return true;
  } catch {
    return false;
  }
}
