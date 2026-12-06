"use client";

import React, { useState, useEffect } from "react";
import { API_V1_BASE } from "../lib/api";

interface VoiceSettingsModalProps {
  isOpen: boolean;
  onClose: () => void;
  language: "en" | "ml";
  setLanguage: (lang: "en" | "ml") => void;
}

interface ElevenLabsConfig {
  has_api_key: boolean;
  voice_id: string;
  agent_id: string | null;
  model_id: string;
  status: string;
}

export const VoiceSettingsModal: React.FC<VoiceSettingsModalProps> = ({
  isOpen,
  onClose,
  language,
  setLanguage,
}) => {
  const [speechRate, setSpeechRate] = useState(1.0);
  const [speechPitch, setSpeechPitch] = useState(1.0);
  const [selectedVoice, setSelectedVoice] = useState("Rachel (ElevenLabs Multilingual v2)");
  const [bargeInSensitivity, setBargeInSensitivity] = useState("High (< 100ms)");
  const [elevenLabsConfig, setElevenLabsConfig] = useState<ElevenLabsConfig | null>(null);
  const [isTestingVoice, setIsTestingVoice] = useState(false);
  const [testStatus, setTestStatus] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    let active = true;
    const fetchElevenLabsStatus = async () => {
      try {
        const res = await fetch(`${API_V1_BASE}/voice/elevenlabs/config`);
        if (res.ok && active) {
          const json = await res.json();
          setElevenLabsConfig(json.data);
        }
      } catch {
        // Fallback
      }
    };
    fetchElevenLabsStatus();
    return () => {
      active = false;
    };
  }, [isOpen]);

  const handleTestVoice = async () => {
    setIsTestingVoice(true);
    setTestStatus("Synthesizing speech...");
    try {
      const sampleText =
        language === "ml"
          ? "നമസ്കാരം! AWY വോയ്‌സ് അസിസ്റ്റന്റ് സജീവമാണ്."
          : "Hello! AWY voice assistant is online and grounded in verified vehicle data.";

      const res = await fetch(`${API_V1_BASE}/voice/elevenlabs/tts`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text: sampleText,
          voice_id: elevenLabsConfig?.voice_id,
        }),
      });

      const json = await res.json();
      if (json.data?.audio_base64) {
        const mime = json.data.content_type || "audio/wav";
        const audio = new Audio(`data:${mime};base64,${json.data.audio_base64}`);
        audio.onended = () => {
          setIsTestingVoice(false);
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
      }
    } catch {
      setIsTestingVoice(false);
      setTestStatus("Connection failed");
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div onClick={onClose} className="fixed inset-0 bg-slate-900/30 backdrop-blur-xs" />

      <div className="relative w-full max-w-lg rounded-3xl border border-slate-200 bg-white p-6 shadow-2xl z-10 animate-in fade-in zoom-in-95 duration-150 max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div>
            <h3 className="text-base font-bold text-slate-900">Voice & AI Engine Settings</h3>
            <p className="text-xs text-slate-500">Configure ElevenLabs voice, model parameters, and ground rules</p>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            ✕
          </button>
        </div>

        <div className="mt-4 space-y-4 text-xs text-slate-700">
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

            <div className="flex items-center justify-between pt-1 border-t border-indigo-100/80">
              <span className="text-[11px] font-mono text-slate-500">
                Voice ID: {elevenLabsConfig?.voice_id || "21m00Tcm4TlvDq8ikWAM"}
              </span>
              <button
                onClick={handleTestVoice}
                disabled={isTestingVoice}
                className="flex items-center space-x-1.5 rounded-xl bg-indigo-600 px-3 py-1.5 text-[11px] font-semibold text-white shadow-2xs hover:bg-indigo-700 disabled:opacity-50 transition"
              >
                {isTestingVoice ? (
                  <span>Testing...</span>
                ) : (
                  <>
                    <svg className="h-3 w-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z" />
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                    </svg>
                    <span>Test Voice</span>
                  </>
                )}
              </button>
            </div>
            {testStatus && (
              <p className="mt-2 text-[10px] text-indigo-700 font-medium">{testStatus}</p>
            )}
          </div>

          {/* Vehicle Intelligence Grounding Status */}
          <div className="rounded-2xl border border-emerald-100 bg-emerald-50/50 p-3.5 flex items-start space-x-3">
            <span className="mt-0.5 text-base">🛡️</span>
            <div>
              <h4 className="font-bold text-slate-900 text-xs">Zero-Hallucination Vehicle Database Active</h4>
              <p className="text-[11px] text-slate-600 mt-0.5">
                All specifications, variants, prices, and features are strictly grounded in our verified inventory database. Unknown models are explicitly acknowledged.
              </p>
            </div>
          </div>

          {/* Language Selection */}
          <div>
            <label className="block font-semibold text-slate-800 mb-1">Language & Dialect</label>
            <div className="grid grid-cols-2 gap-2">
              <button
                onClick={() => setLanguage("en")}
                className={`rounded-xl border p-2 text-center font-medium transition ${
                  language === "en"
                    ? "border-blue-500 bg-blue-50 text-blue-700 font-bold"
                    : "border-slate-200 hover:bg-slate-50"
                }`}
              >
                English (US / Global)
              </button>
              <button
                onClick={() => setLanguage("ml")}
                className={`rounded-xl border p-2 text-center font-medium transition ${
                  language === "ml"
                    ? "border-blue-500 bg-blue-50 text-blue-700 font-bold"
                    : "border-slate-200 hover:bg-slate-50"
                }`}
              >
                മലയാളം (Malayalam)
              </button>
            </div>
          </div>

          {/* Voice Model Selector */}
          <div>
            <label className="block font-semibold text-slate-800 mb-1">Synthesizer Voice Profile</label>
            <select
              value={selectedVoice}
              onChange={(e) => setSelectedVoice(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-white p-2 text-xs text-slate-800 focus:border-blue-500"
            >
              <option value="Rachel (ElevenLabs Multilingual v2)">Rachel (ElevenLabs Multilingual v2)</option>
              <option value="Adam (ElevenLabs Expressive Deep)">Adam (ElevenLabs Expressive Deep)</option>
              <option value="Google US English / Gemini Neural">Google US English / Gemini Neural</option>
              <option value="Malayalam Natural Voice Engine">Malayalam Natural Voice Engine</option>
            </select>
          </div>

          {/* Speech Rate Slider */}
          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="font-semibold text-slate-800">Speaking Rate</label>
              <span className="text-slate-500">{speechRate.toFixed(1)}x</span>
            </div>
            <input
              type="range"
              min="0.7"
              max="1.5"
              step="0.1"
              value={speechRate}
              onChange={(e) => setSpeechRate(parseFloat(e.target.value))}
              className="w-full accent-blue-600"
            />
          </div>

          {/* Speech Pitch Slider */}
          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="font-semibold text-slate-800">Pitch & Cadence</label>
              <span className="text-slate-500">{speechPitch.toFixed(1)}</span>
            </div>
            <input
              type="range"
              min="0.8"
              max="1.2"
              step="0.05"
              value={speechPitch}
              onChange={(e) => setSpeechPitch(parseFloat(e.target.value))}
              className="w-full accent-blue-600"
            />
          </div>

          {/* Interruption Barge-in Latency */}
          <div>
            <label className="block font-semibold text-slate-800 mb-1">Barge-In Interruption Sensitivity</label>
            <select
              value={bargeInSensitivity}
              onChange={(e) => setBargeInSensitivity(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-white p-2 text-xs text-slate-800 focus:border-blue-500"
            >
              <option value="High (< 100ms)">High (Instant Cutoff &lt; 100ms)</option>
              <option value="Medium (200ms)">Medium (Standard 200ms)</option>
              <option value="Manual Only">Manual Interrupt Only</option>
            </select>
          </div>
        </div>

        <div className="mt-6 flex justify-end space-x-2">
          <button
            onClick={onClose}
            className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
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
          </button>
        </div>
      </div>
    </div>
  );
};
