"use client";

import React, { useEffect, useRef, useState } from "react";
import { API_V1_BASE } from "../lib/api";
import {
  AudioInputOption,
  MicMonitorHandle,
  VoiceRecorderHandle,
  getSelectedMicDeviceId,
  listAudioInputs,
  setSelectedMicDeviceId,
  startMicLevelMonitor,
  startVoiceRecorder,
  voiceAudioEngine,
} from "../lib/voiceAudio";

interface VoiceSettingsModalProps {
  isOpen: boolean;
  onClose: () => void;
  language: "en" | "ml";
  setLanguage: (lang: "en" | "ml") => void;
}

interface ProviderDiagnostics {
  configured: boolean;
  llm_provider?: string;
  llm_model?: string;
  gemini_configured?: boolean;
  tts_provider?: string;
  voice_id: string | null;
  agent_id: string | null;
  model_id: string;
  tts_status: string;
  convai_status: string;
  models_status: string;
  voice_status: string;
  ready_for_agent_sdk: boolean;
  ready_for_tts: boolean;
  message: string;
  tts_detail?: string;
  convai_detail?: string;
}

export const VoiceSettingsModal: React.FC<VoiceSettingsModalProps> = ({
  isOpen,
  onClose,
  language,
  setLanguage,
}) => {
  const [micDevices, setMicDevices] = useState<AudioInputOption[]>([]);
  const [selectedMic, setSelectedMic] = useState("");
  const [micLevel, setMicLevel] = useState(0);
  const [micTesting, setMicTesting] = useState(false);

  const [diagnostics, setDiagnostics] = useState<ProviderDiagnostics | null>(null);
  const [loadingVerify, setLoadingVerify] = useState(false);
  const [isTestingVoice, setIsTestingVoice] = useState(false);
  const [testStatus, setTestStatus] = useState<string | null>(null);

  const generation = useRef(0);
  const micMonitorRef = useRef<MicMonitorHandle | null>(null);
  const loopRecorderRef = useRef<VoiceRecorderHandle | null>(null);
  const [isLoopbackTesting, setIsLoopbackTesting] = useState(false);

  useEffect(() => {
    if (!isOpen) return;
    let active = true;

    const timer = window.setTimeout(() => {
      setSelectedMic(getSelectedMicDeviceId());
      setLoadingVerify(true);

      void Promise.all([
        fetch(`${API_V1_BASE}/voice/elevenlabs/verify`)
          .then((r) => (r.ok ? r.json() : null))
          .catch(() => null),
        listAudioInputs(),
      ]).then(([verifyJson, inputs]) => {
        if (!active) return;
        if (verifyJson?.data) {
          setDiagnostics(verifyJson.data as ProviderDiagnostics);
        }
        setMicDevices(inputs);
        setLoadingVerify(false);
      });
    }, 0);

    return () => {
      active = false;
      generation.current++;
      voiceAudioEngine.stopPlayback();
      setIsTestingVoice(false);
      window.clearTimeout(timer);
      micMonitorRef.current?.stop();
      micMonitorRef.current = null;
      loopRecorderRef.current?.cancel();
      loopRecorderRef.current = null;
      setMicTesting(false);
      setIsLoopbackTesting(false);
    };
  }, [isOpen]);

  const handleLoopbackMicTest = async () => {
    if (isLoopbackTesting) {
      loopRecorderRef.current?.stopAndSubmit();
      return;
    }
    micMonitorRef.current?.stop();
    micMonitorRef.current = null;
    setMicTesting(false);
    voiceAudioEngine.stopPlayback();
    voiceAudioEngine.unlockAudio();

    const epoch = ++generation.current;
    setIsLoopbackTesting(true);
    setTestStatus("Recording 3s microphone sample — speak normally...");
    try {
      const rec = await startVoiceRecorder(
        selectedMic || undefined,
        {
          onLevel: (lvl) => {
            if (generation.current === epoch) setMicLevel(lvl);
          },
          onError: (msg) => {
            if (generation.current !== epoch) return;
            setIsLoopbackTesting(false);
            setTestStatus(msg);
          },
          onComplete: async (clip) => {
            if (generation.current !== epoch) return;
            loopRecorderRef.current = null;
            setMicLevel(0);
            if (clip.peakLevel < 1) {
              setIsLoopbackTesting(false);
              setTestStatus("Mic recorded silence (peak < 1%). Check input device selection or mic mute switch.");
              return;
            }
            setTestStatus(`Playing back ${(clip.durationMs / 1000).toFixed(1)}s mic recording (peak ${clip.peakLevel}%)...`);
            await voiceAudioEngine.playBase64Audio(clip.base64, clip.mimeType, {
              onEnded: () => {
                if (generation.current !== epoch) return;
                setIsLoopbackTesting(false);
                setTestStatus(`Mic playback verified cleanly (peak ${clip.peakLevel}%).`);
              },
              onError: (err) => {
                if (generation.current !== epoch) return;
                setIsLoopbackTesting(false);
                setTestStatus(err);
              },
            });
          },
        },
        { maxDurationMs: 3200, silenceStopMs: 3200, idleTimeoutMs: 3200 }
      );
      if (generation.current !== epoch) {
        rec.cancel();
        return;
      }
      loopRecorderRef.current = rec;
    } catch {
      setIsLoopbackTesting(false);
      setTestStatus("Microphone permission denied or hardware unavailable.");
    }
  };

  const handleToggleMicTest = async () => {
    if (micTesting) {
      micMonitorRef.current?.stop();
      micMonitorRef.current = null;
      setMicTesting(false);
      return;
    }

    setTestStatus(null);
    try {
      voiceAudioEngine.unlockAudio();
      const epoch = ++generation.current;
      const handle = await startMicLevelMonitor(
        selectedMic || undefined,
        (lvl) => setMicLevel(lvl)
      );
      if (generation.current !== epoch) { handle.stop(); return; }
      micMonitorRef.current = handle;
      setMicTesting(true);
      const refreshed = await listAudioInputs();
      setMicDevices(refreshed);
    } catch {
      setTestStatus("Microphone permission denied or no input device detected.");
      setMicTesting(false);
    }
  };

  const handleTestVoice = async () => {
    voiceAudioEngine.unlockAudio();
    const epoch = generation.current;
    setIsTestingVoice(true);
    setTestStatus("Synthesizing custom ElevenLabs voice...");
    try {
      const sampleText =
        language === "ml"
          ? "നമസ്കാരം, ഞാൻ AWY, നിങ്ങളുടെ സ്വകാര്യ ഓട്ടോമോട്ടീവ് സഹായിയാണ്. ഇന്ന് എങ്ങനെ സഹായിക്കാം?"
          : "Hello, I am AWY, your personal automotive companion. How can I help you today?";

      const res = await fetch(`${API_V1_BASE}/voice/elevenlabs/tts`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text: sampleText,
          voice_id: diagnostics?.voice_id || undefined,
          model_id: diagnostics?.model_id || undefined,
        }),
      });

      const json = await res.json();
      if (generation.current !== epoch) return;
      const payload = json.data || {};
      if (payload.audio_base64 && payload.provider === "elevenlabs") {
        const played = await voiceAudioEngine.playBase64Audio(
          payload.audio_base64,
          payload.content_type || "audio/mpeg",
          {
            onEnded: () => {
              setIsTestingVoice(false);
              setTestStatus(`Played via ElevenLabs custom voice (${payload.latency_ms} ms)`);
            },
            onError: (reason) => {
              setIsTestingVoice(false);
              setTestStatus(reason);
            },
          }
        );
        if (!played) {
          setIsTestingVoice(false);
<<<<<<< HEAD
          setTestStatus(`Played via ${json.data.provider} (${json.data.latency_ms}ms)`);
        };
        audio.onerror = () => {
          setIsTestingVoice(false);
          setTestStatus("Playback error");
        };
        await audio.play();
      } else if (typeof window !== "undefined" && "speechSynthesis" in window) {
        window.speechSynthesis.cancel();
        const utt = new SpeechSynthesisUtterance(sampleText);
        utt.lang = language === "ml" ? "ml-IN" : "en-IN";
        utt.rate = speechRate;
        utt.pitch = speechPitch;
        utt.onend = () => {
          setIsTestingVoice(false);
          setTestStatus("Played via browser speech synthesis fallback");
        };
        utt.onerror = () => {
          setIsTestingVoice(false);
          setTestStatus("Browser speech playback error");
        };
        window.speechSynthesis.speak(utt);
      } else {
        setIsTestingVoice(false);
        setTestStatus("No audio returned");
=======
        }
        return;
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c
      }

      setIsTestingVoice(false);
      setTestStatus(
        `ElevenLabs custom voice unavailable (${payload.provider_status || "unconfigured"}): ${
          payload.error_detail || payload.message || "Check ElevenLabs API key and credits. No fallback voice played."
        }`
      );
    } catch {
      setIsTestingVoice(false);
      setTestStatus("Failed to reach AWY backend voice service.");
    }
  };

  const handleSave = () => {
    setSelectedMicDeviceId(selectedMic);
    micMonitorRef.current?.stop();
    micMonitorRef.current = null;
    loopRecorderRef.current?.cancel();
    loopRecorderRef.current = null;
    setMicTesting(false);
    setIsLoopbackTesting(false);
    onClose();
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div onClick={handleSave} className="fixed inset-0 bg-slate-900/30 backdrop-blur-xs" />

      <div className="relative z-10 max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-3xl border border-slate-200 bg-white p-6 shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div>
            <h3 className="text-base font-bold text-slate-900">Voice &amp; Microphone Diagnostics</h3>
            <p className="text-xs text-slate-500">
              Select microphone device, inspect ElevenLabs capabilities, and verify audio playback
            </p>
          </div>
          <button
            type="button"
            onClick={handleSave}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            ✕
          </button>
        </div>

        <div className="mt-4 space-y-4 text-xs text-slate-700">
<<<<<<< HEAD
          {/* ElevenLabs Status Card */}
          <div className="rounded-2xl border border-indigo-100 bg-gradient-to-br from-indigo-50/60 to-purple-50/40 p-4">
            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center space-x-2">
                <span className={`h-2.5 w-2.5 rounded-full ${elevenLabsConfig?.has_api_key ? "bg-emerald-500" : "bg-blue-500"}`} />
                <span className="font-bold text-slate-900">ElevenLabs Conversational Pipeline</span>
              </div>
              <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                elevenLabsConfig?.has_api_key ? "bg-emerald-100 text-emerald-800" : "bg-blue-100 text-blue-800"
              }`}>
                {elevenLabsConfig?.has_api_key ? "API Active" : "Browser Speech Fallback"}
              </span>
            </div>
            <p className="text-[11px] text-slate-600 mb-3">
              {elevenLabsConfig?.has_api_key
                ? "Connected to ElevenLabs Multilingual Neural TTS with low-latency streaming."
                : "ElevenLabs API key not configured in backend .env (ELEVENLABS_API_KEY). Using browser speech synthesis fallback."}
            </p>
=======
          {/* Live ElevenLabs Provider Status */}
          <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4 space-y-2">
            <div className="flex items-center justify-between">
              <span className="font-bold text-slate-900">Gemini + ElevenLabs Pipeline</span>
              <span
                className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold ${
                  diagnostics?.ready_for_tts
                    ? "bg-emerald-100 text-emerald-800"
                    : "bg-amber-100 text-amber-800"
                }`}
              >
                {loadingVerify
                  ? "Verifying..."
                  : diagnostics?.ready_for_tts
                    ? "ElevenLabs Custom Voice Active"
                    : diagnostics?.configured
                      ? `TTS Unavailable (${diagnostics.tts_status})`
                      : "Unconfigured"}
              </span>
            </div>
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c

            {diagnostics && (
              <div className="grid grid-cols-2 gap-1.5 text-[11px] text-slate-600">
                <div>
                  <span className="font-semibold text-slate-800">LLM:</span>{" "}
                  <span className="font-mono">{diagnostics.llm_provider || "gemini"} ({diagnostics.llm_model || "gemini-2.5-flash"})</span>
                </div>
                <div>
                  <span className="font-semibold text-slate-800">TTS:</span>{" "}
                  <span className="font-mono">{diagnostics.tts_provider || "elevenlabs"}</span>
                </div>
                <div>
                  <span className="font-semibold text-slate-800">Voice ID:</span>{" "}
                  <span className="font-mono">{diagnostics.voice_id || "missing"}</span>
                </div>
                <div>
                  <span className="font-semibold text-slate-800">Model ID:</span>{" "}
                  <span className="font-mono">{diagnostics.model_id}</span>
                </div>
                <div>
                  <span className="font-semibold text-slate-800">TTS Status:</span>{" "}
                  {diagnostics.tts_status}
                </div>
                <div>
                  <span className="font-semibold text-slate-800">Voice Check:</span>{" "}
                  {diagnostics.voice_status}
                </div>
              </div>
            )}

            {diagnostics?.message && (
              <p className="text-[11px] text-slate-700">{diagnostics.message}</p>
            )}

            <div className="flex items-center justify-between border-t border-slate-200 pt-2">
              <span className="text-[11px] text-slate-500">
                Strict ElevenLabs TTS mode (no silent browser voice fallback)
              </span>
              <button
                type="button"
                onClick={() => void handleTestVoice()}
                disabled={isTestingVoice}
                className="rounded-xl bg-indigo-600 px-3 py-1.5 text-[11px] font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                {isTestingVoice ? "Speaking..." : "Test Custom Voice"}
              </button>
            </div>
            {testStatus && <p className="text-[11px] font-medium text-indigo-700">{testStatus}</p>}
          </div>

          {/* Microphone Input Device & Live Level Check */}
          <div className="rounded-2xl border border-slate-200 bg-white p-4 space-y-2.5">
            <div className="flex items-center justify-between">
              <label className="font-semibold text-slate-800">Microphone Input Device</label>
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => void handleLoopbackMicTest()}
                  className={`rounded-lg px-2.5 py-1 text-[11px] font-semibold ${
                    isLoopbackTesting
                      ? "bg-emerald-600 text-white"
                      : "border border-indigo-200 bg-indigo-50 text-indigo-700 hover:bg-indigo-100"
                  }`}
                >
                  {isLoopbackTesting ? "Recording 3s..." : "Record & Play Mic"}
                </button>
                <button
                  type="button"
                  onClick={() => void handleToggleMicTest()}
                  className={`rounded-lg px-2.5 py-1 text-[11px] font-semibold ${
                    micTesting
                      ? "bg-rose-600 text-white"
                      : "border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  {micTesting ? "Stop Meter" : "Level Meter"}
                </button>
              </div>
            </div>

            <select
              value={selectedMic}
              onChange={(e) => setSelectedMic(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-white p-2 text-xs text-slate-800"
            >
              <option value="">System Default Microphone</option>
              {micDevices.map((d) => (
                <option key={d.deviceId} value={d.deviceId}>
                  {d.label}
                </option>
              ))}
            </select>

            <div className="space-y-1">
              <div className="flex justify-between text-[10px] text-slate-500">
                <span>Live Audio Input Level</span>
                <span>{micLevel}%</span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full bg-indigo-600 transition-all duration-75"
                  style={{ width: `${micLevel}%` }}
                />
              </div>
            </div>
          </div>

          {/* Language Selection */}
          <div>
            <label className="mb-1 block font-semibold text-slate-800">Language &amp; Dialect</label>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setLanguage("en")}
                className={`rounded-xl border p-2 text-center font-medium transition ${
                  language === "en"
                    ? "border-indigo-500 bg-indigo-50 font-bold text-indigo-700"
                    : "border-slate-200 hover:bg-slate-50"
                }`}
              >
                English (India)
              </button>
              <button
                type="button"
                onClick={() => setLanguage("ml")}
                className={`rounded-xl border p-2 text-center font-medium transition ${
                  language === "ml"
                    ? "border-indigo-500 bg-indigo-50 font-bold text-indigo-700"
                    : "border-slate-200 hover:bg-slate-50"
                }`}
              >
                മലയാളം (Malayalam)
              </button>
            </div>
          </div>
        </div>

        <div className="mt-6 flex justify-end space-x-2">
          <button
            type="button"
            onClick={handleSave}
            className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
          >
<<<<<<< HEAD
            Cancel
          </button>
          <button
            onClick={() => {
              try {
                window.localStorage.setItem(
                  "awy_voice_settings",
                  JSON.stringify({ speechRate, speechPitch, selectedVoice, bargeInSensitivity })
                );
              } catch {
                // ignore storage errors
              }
              onClose();
            }}
            className="rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-blue-700"
          >
            Save Settings
=======
            Save &amp; Apply
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c
          </button>
        </div>
      </div>
    </div>
  );
};
