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
}

export function getStoredVoicePrefs(): StoredVoicePrefs {
  if (typeof window === "undefined") {
    return { speechRate: 1.0, speechPitch: 1.0 };
  }
  try {
    const raw = window.localStorage.getItem(VOICE_PREFS_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      return {
        speechRate: Number(parsed.speechRate) || 1.0,
        speechPitch: Number(parsed.speechPitch) || 1.0,
      };
    }
  } catch {
    // ignore corrupt storage
  }
  return { speechRate: 1.0, speechPitch: 1.0 };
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
}

export const voiceAudioEngine = new SharedVoiceAudioEngine();

export interface MicMonitorHandle {
  stream: MediaStream;
  stop: () => void;
}

export interface RecordedSpeechClip {
  base64: string;
  mimeType: string;
  peakLevel: number;
  durationMs: number;
}

export interface VoiceRecorderHandle {
  stopAndSubmit: () => void;
  cancel: () => void;
}

async function openHighQualityMicStream(deviceId?: string): Promise<MediaStream> {
  const baseAudio: MediaTrackConstraints = {
    echoCancellation: true,
    noiseSuppression: true,
    autoGainControl: true,
  };
  try {
    return await navigator.mediaDevices.getUserMedia({
      audio: deviceId ? { ...baseAudio, deviceId: { ideal: deviceId } } : baseAudio,
    });
  } catch {
    return await navigator.mediaDevices.getUserMedia({ audio: true });
  }
}

export async function blobToBase64(blob: Blob): Promise<string> {
  const buf = await blob.arrayBuffer();
  const bytes = new Uint8Array(buf);
  let binary = "";
  const chunkSize = 0x8000;
  for (let i = 0; i < bytes.length; i += chunkSize) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
  }
  return window.btoa(binary);
}

function attachRmsAnalyser(
  stream: MediaStream,
  onLevel: (percent: number, peak: number) => void
): () => void {
  const Ctx =
    window.AudioContext ||
    (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;

  let analyser: AnalyserNode | null = null;
  let source: MediaStreamAudioSourceNode | null = null;
  let rafId = 0;
  let stopped = false;
  let peakLevel = 0;

  if (Ctx) {
    const ctx = voiceAudioEngine.getAudioContext() || new Ctx();
    if (ctx.state === "suspended") {
      void ctx.resume().catch(() => {});
    }
    source = ctx.createMediaStreamSource(stream);
    analyser = ctx.createAnalyser();
    analyser.fftSize = 1024;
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
      if (pct > peakLevel) peakLevel = pct;
      onLevel(pct, peakLevel);
      rafId = window.requestAnimationFrame(tick);
    };
    rafId = window.requestAnimationFrame(tick);
  }

  return () => {
    stopped = true;
    if (rafId) window.cancelAnimationFrame(rafId);
    try {
      source?.disconnect();
      analyser?.disconnect();
    } catch {
      // ignore
    }
    onLevel(0, peakLevel);
  };
}

export async function startMicLevelMonitor(
  deviceId: string | undefined,
  onLevel: (percent: number) => void
): Promise<MicMonitorHandle> {
  const stream = await openHighQualityMicStream(deviceId);
  voiceAudioEngine.unlockAudio();
  const stopMeter = attachRmsAnalyser(stream, (pct) => onLevel(pct));

  return {
    stream,
    stop: () => {
      stopMeter();
      stream.getTracks().forEach((track) => track.stop());
    },
  };
}

/**
 * Single-stream MediaRecorder + VAD capture using the browser's native sample rate
 * (eliminating Bluetooth/Windows HFP 8-16kHz call-mode degradation and dual-mic clashes).
 */
export async function startVoiceRecorder(
  deviceId: string | undefined,
  callbacks: {
    onLevel: (percent: number) => void;
    onSpeechDetected?: () => void;
    onComplete: (clip: RecordedSpeechClip) => void;
    onError: (message: string) => void;
  },
  options: { maxDurationMs?: number; silenceStopMs?: number; idleTimeoutMs?: number } = {}
): Promise<VoiceRecorderHandle> {
  if (typeof MediaRecorder === "undefined") {
    throw new Error("MediaRecorder unsupported");
  }

  const maxDurationMs = options.maxDurationMs ?? 18000;
  const silenceStopMs = options.silenceStopMs ?? 1500;
  const idleTimeoutMs = options.idleTimeoutMs ?? 9000;

  const stream = await openHighQualityMicStream(deviceId);
  voiceAudioEngine.unlockAudio();

  const candidateTypes = [
    "audio/webm;codecs=opus",
    "audio/webm",
    "audio/ogg;codecs=opus",
    "audio/mp4",
  ];
  const selectedMime = candidateTypes.find((t) => MediaRecorder.isTypeSupported(t)) || "";
  const recorder = selectedMime
    ? new MediaRecorder(stream, { mimeType: selectedMime, audioBitsPerSecond: 64000 })
    : new MediaRecorder(stream, { audioBitsPerSecond: 64000 });

  const chunks: Blob[] = [];
  const startedAt = Date.now();
  let peakLevel = 0;
  let heardSpeech = false;
  let lastSpeechAt = startedAt;
  let cancelled = false;
  let finishing = false;

  const stopTracksAndTimers = () => {
    window.clearInterval(vadTimer);
    window.clearTimeout(maxTimer);
    stopMeter();
    stream.getTracks().forEach((t) => t.stop());
  };

  const stopMeter = attachRmsAnalyser(stream, (pct, peak) => {
    peakLevel = Math.max(peakLevel, peak);
    callbacks.onLevel(pct);
    if (pct >= 4) {
      if (!heardSpeech) {
        heardSpeech = true;
        callbacks.onSpeechDetected?.();
      }
      lastSpeechAt = Date.now();
    }
  });

  const finalize = () => {
    if (finishing || cancelled) return;
    finishing = true;
    try {
      if (recorder.state === "recording") {
        recorder.stop();
      }
    } catch {
      stopTracksAndTimers();
    }
  };

  const vadTimer = window.setInterval(() => {
    const now = Date.now();
    if (heardSpeech && now - lastSpeechAt >= silenceStopMs) {
      finalize();
    } else if (!heardSpeech && now - startedAt >= idleTimeoutMs) {
      finalize();
    }
  }, 150);

  const maxTimer = window.setTimeout(finalize, maxDurationMs);

  recorder.ondataavailable = (evt) => {
    if (evt.data && evt.data.size > 0) chunks.push(evt.data);
  };

  recorder.onerror = () => {
    stopTracksAndTimers();
    if (!cancelled) callbacks.onError("Audio recording hardware error occurred.");
  };

  recorder.onstop = () => {
    stopTracksAndTimers();
    if (cancelled) return;
    const outMime = recorder.mimeType || selectedMime || "audio/webm";
    const blob = new Blob(chunks, { type: outMime });
    const durationMs = Date.now() - startedAt;
    void blobToBase64(blob)
      .then((base64) => {
        callbacks.onComplete({ base64, mimeType: outMime, peakLevel, durationMs });
      })
      .catch(() => {
        callbacks.onError("Failed to encode recorded audio.");
      });
  };

  recorder.start(250);

  return {
    stopAndSubmit: () => finalize(),
    cancel: () => {
      cancelled = true;
      finishing = true;
      stopTracksAndTimers();
      try {
        if (recorder.state !== "inactive") recorder.stop();
      } catch {
        // ignore
      }
    },
  };
}
