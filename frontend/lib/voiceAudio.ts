"use client";

export type VoiceConnectionState =
  | "Disconnected"
  | "Connecting"
  | "Listening"
  | "Thinking"
  | "Speaking"
  | "Error";

export interface AudioInputOption {
  deviceId: string;
  label: string;
}

const MIC_STORAGE_KEY = "awy_mic_device_id";
const VOICE_PREFS_STORAGE_KEY = "awy_voice_prefs";

export interface StoredVoicePrefs {
  speechRate: number;
  speechPitch: number;
  preferAgentSdk: boolean;
}

export function getStoredVoicePrefs(): StoredVoicePrefs {
  if (typeof window === "undefined") {
    return { speechRate: 1.0, speechPitch: 1.0, preferAgentSdk: false };
  }
  try {
    const raw = window.localStorage.getItem(VOICE_PREFS_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      return {
        speechRate: Number(parsed.speechRate) || 1.0,
        speechPitch: Number(parsed.speechPitch) || 1.0,
        preferAgentSdk: parsed.preferAgentSdk === true,
      };
    }
  } catch {
    // ignore corrupt storage
  }
  return { speechRate: 1.0, speechPitch: 1.0, preferAgentSdk: false };
}

export function saveStoredVoicePrefs(prefs: StoredVoicePrefs): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(VOICE_PREFS_STORAGE_KEY, JSON.stringify(prefs));
  } catch {
    // ignore quota issues
  }
}

export function getSelectedMicDeviceId(): string {
  if (typeof window === "undefined") return "";
  try {
    return window.localStorage.getItem(MIC_STORAGE_KEY) || "";
  } catch {
    return "";
  }
}

export function setSelectedMicDeviceId(deviceId: string): void {
  if (typeof window === "undefined") return;
  try {
    if (deviceId) {
      window.localStorage.setItem(MIC_STORAGE_KEY, deviceId);
    } else {
      window.localStorage.removeItem(MIC_STORAGE_KEY);
    }
  } catch {
    // ignore storage errors
  }
}

export async function listAudioInputs(): Promise<AudioInputOption[]> {
  if (typeof navigator === "undefined" || !navigator.mediaDevices?.enumerateDevices) {
    return [];
  }
  try {
    const devices = await navigator.mediaDevices.enumerateDevices();
    return devices
      .filter((d) => d.kind === "audioinput")
      .map((d, idx) => ({
        deviceId: d.deviceId,
        label: d.label || `Microphone ${idx + 1}`,
      }));
  } catch {
    return [];
  }
}

class SharedVoiceAudioEngine {
  private audioCtx: AudioContext | null = null;
  private cancelPending?: () => void;
  private generation = 0;
  private activeAudio: HTMLAudioElement | null = null;
  private activeObjectUrl: string | null = null;

  /**
   * Must be invoked synchronously inside a user click gesture so Chromium/Safari
   * allow subsequent async TTS audio playback after network roundtrips.
   */
  unlockAudio(): void {
    if (typeof window === "undefined") return;
    try {
      const Ctx =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (Ctx) {
        if (!this.audioCtx) {
          this.audioCtx = new Ctx();
        }
        if (this.audioCtx.state === "suspended") {
          void this.audioCtx.resume().catch(() => {});
        }
      }
    } catch {
      // Non-blocking browser policy fallback
    }
  }

  getAudioContext(): AudioContext | null {
    return this.audioCtx;
  }

  stopPlayback(): void {
    this.generation++;
    this.cancelPending?.();
    this.cancelPending = undefined;
    if (this.activeAudio) {
      this.activeAudio.onplay = this.activeAudio.onended = this.activeAudio.onerror = null;
      try {
        this.activeAudio.pause();
        this.activeAudio.currentTime = 0;
      } catch {
        // ignore
      }
      this.activeAudio = null;
    }
    if (this.activeObjectUrl) {
      URL.revokeObjectURL(this.activeObjectUrl);
      this.activeObjectUrl = null;
    }
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
  }

  async playBase64Audio(
    audioB64: string,
    mimeType = "audio/mpeg",
    handlers: {
      onPlay?: () => void;
      onEnded?: () => void;
      onError?: (reason: string) => void;
    } = {}
  ): Promise<boolean> {
    if (typeof window === "undefined" || !audioB64) return false;
    this.stopPlayback();

    try {
      const binary = window.atob(audioB64);
      const bytes = new Uint8Array(binary.length);
      for (let i = 0; i < binary.length; i++) {
        bytes[i] = binary.charCodeAt(i);
      }

      const detectedMime =
        audioB64.startsWith("SUQz") || audioB64.startsWith("//") ? "audio/mpeg" : mimeType;
      const blob = new Blob([bytes], { type: detectedMime });
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      this.activeAudio = audio;
      this.activeObjectUrl = url;

      return await new Promise<boolean>((resolve) => {
        // A cancelled playback was handled. Never replay it via fallback.
        this.cancelPending = () => resolve(true);
        audio.onplay = () => {
          handlers.onPlay?.();
        };
        audio.onended = () => {
          if (this.activeAudio !== audio) return;
          this.cancelPending = undefined;
          this.stopPlayback();
          handlers.onEnded?.();
          resolve(true);
        };
        audio.onerror = () => {
          if (this.activeAudio !== audio) return;
          this.cancelPending = undefined;
          this.stopPlayback();
          handlers.onError?.("Browser failed to decode incoming TTS audio.");
          resolve(false);
        };
        audio.play().catch((err: unknown) => {
          const msg = err instanceof Error ? err.message : "Audio playback blocked by browser autoplay policy.";
          if (this.activeAudio !== audio) return;
          this.cancelPending = undefined;
          this.stopPlayback();
          handlers.onError?.(msg);
          resolve(false);
        });
      });
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to decode audio payload.";
      handlers.onError?.(msg);
      return false;
    }
  }

  speakBrowserFallback(
    text: string,
    language: "en" | "ml",
    rate = 1.0,
    pitch = 1.0,
    handlers: {
      onStart?: () => void;
      onEnd?: () => void;
      onError?: (reason: string) => void;
    } = {}
  ): boolean {
    if (typeof window === "undefined" || !("speechSynthesis" in window) || !text.trim()) {
      return false;
    }
    try {
      this.stopPlayback();
      const current = this.generation;
      const utterance = new SpeechSynthesisUtterance(text);
      const voices = window.speechSynthesis.getVoices();
      const targetPrefix = language === "ml" ? "ml" : "en-IN";
      const matched =
        voices.find((v) => v.lang.toLowerCase().startsWith(targetPrefix.toLowerCase())) ||
        voices.find((v) => v.lang.toLowerCase().startsWith(language === "ml" ? "ml" : "en"));

      if (matched) {
        utterance.voice = matched;
        utterance.lang = matched.lang;
      } else {
        utterance.lang = language === "ml" ? "ml-IN" : "en-IN";
      }
      utterance.rate = rate;
      utterance.pitch = pitch;
      utterance.onstart = () => { if (current === this.generation) handlers.onStart?.(); };
      utterance.onend = () => { if (current === this.generation) handlers.onEnd?.(); };
      utterance.onerror = (ev) => {
        if (current !== this.generation) return;
        handlers.onError?.(ev.error || "Browser speech synthesis failed.");
      };
      window.speechSynthesis.speak(utterance);
      return true;
    } catch {
      handlers.onError?.("Browser speech synthesis is unavailable.");
      return false;
    }
  }
}

export const voiceAudioEngine = new SharedVoiceAudioEngine();

export interface MicMonitorHandle {
  stream: MediaStream;
  stop: () => void;
}

export async function startMicLevelMonitor(
  deviceId: string | undefined,
  onLevel: (percent: number) => void,
  onSilenceTimeout?: () => void,
  silenceThresholdMs = 9000
): Promise<MicMonitorHandle> {
  const constraints: MediaStreamConstraints = {
    audio: {
      ...(deviceId ? { deviceId: { exact: deviceId } } : {}),
      echoCancellation: true,
      noiseSuppression: true,
      autoGainControl: true,
      channelCount: 1,
      sampleRate: 16000,
    },
  };

  const stream = await navigator.mediaDevices.getUserMedia(constraints);
  voiceAudioEngine.unlockAudio();

  const Ctx =
    window.AudioContext ||
    (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;

  let analyser: AnalyserNode | null = null;
  let source: MediaStreamAudioSourceNode | null = null;
  let rafId = 0;
  let lastSpeechAt = Date.now();
  let stopped = false;

  if (Ctx) {
    const ctx = voiceAudioEngine.getAudioContext() || new Ctx();
    if (ctx.state === "suspended") {
      await ctx.resume().catch(() => {});
    }
    source = ctx.createMediaStreamSource(stream);
    analyser = ctx.createAnalyser();
    analyser.fftSize = 512;
    source.connect(analyser);

    const buffer = new Uint8Array(analyser.fftSize);
    const tick = () => {
      if (stopped || !analyser) return;
      analyser.getByteTimeDomainData(buffer);
      let sumSquares = 0;
      for (let i = 0; i < buffer.length; i++) {
        const normalized = (buffer[i] - 128) / 128;
        sumSquares += normalized * normalized;
      }
      const rms = Math.sqrt(sumSquares / buffer.length);
      const pct = Math.min(100, Math.round(rms * 420));
      onLevel(pct);
      if (pct >= 4) {
        lastSpeechAt = Date.now();
      } else if (onSilenceTimeout && Date.now() - lastSpeechAt > silenceThresholdMs) {
        onSilenceTimeout();
        return;
      }
      rafId = window.requestAnimationFrame(tick);
    };
    rafId = window.requestAnimationFrame(tick);
  }

  return {
    stream,
    stop: () => {
      stopped = true;
      if (rafId) window.cancelAnimationFrame(rafId);
      try {
        source?.disconnect();
        analyser?.disconnect();
      } catch {
        // ignore
      }
      stream.getTracks().forEach((track) => track.stop());
      onLevel(0);
    },
  };
}
