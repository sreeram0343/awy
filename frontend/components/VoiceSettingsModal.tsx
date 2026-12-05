"use client";

import React, { useEffect, useRef, useState } from "react";
import { API_V1_BASE } from "../lib/api";
import {
  AudioInputOption,
  MicMonitorHandle,
  getSelectedMicDeviceId,
  getStoredVoicePrefs,
  listAudioInputs,
  saveStoredVoicePrefs,
  setSelectedMicDeviceId,
  startMicLevelMonitor,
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
  voice_id: string;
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
  const [speechRate, setSpeechRate] = useState(1.0);
  const [speechPitch, setSpeechPitch] = useState(1.0);
  const [preferAgentSdk, setPreferAgentSdk] = useState(true);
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

  useEffect(() => {
    if (!isOpen) return;
    let active = true;

    const timer = window.setTimeout(() => {
      const prefs = getStoredVoicePrefs();
      setSpeechRate(prefs.speechRate);
      setSpeechPitch(prefs.speechPitch);
      setPreferAgentSdk(prefs.preferAgentSdk);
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
      setMicTesting(false);
    };
  }, [isOpen]);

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
          voice_id: diagnostics?.voice_id,
          model_id: diagnostics?.model_id,
        }),
      });

      const json = await res.json();
      if (generation.current !== epoch) return;
      const payload = json.data || {};
      if (payload.audio_base64) {
        const played = await voiceAudioEngine.playBase64Audio(
          payload.audio_base64,
          payload.content_type || "audio/mpeg",
          {
            onEnded: () => {
              setIsTestingVoice(false);
              setTestStatus(`Played via ElevenLabs (${payload.latency_ms} ms)`);
            },
            onError: (reason) => {
              setIsTestingVoice(false);
              setTestStatus(reason);
            },
          }
        );
        if (!played) {
          setIsTestingVoice(false);
        }
        return;
      }

      const fallbackOk = voiceAudioEngine.speakBrowserFallback(
        sampleText,
        language,
        speechRate,
        speechPitch,
        {
          onStart: () => setTestStatus(`Provider ${payload.provider_status || "unavailable"} — speaking via browser engine`),
          onEnd: () => {
            setIsTestingVoice(false);
            setTestStatus(
              `Played via browser speech (${payload.provider_status || "unconfigured"}: ${payload.error_detail || "check ElevenLabs quota"})`
            );
          },
          onError: (reason) => {
            setIsTestingVoice(false);
            setTestStatus(reason);
          },
        }
      );
      if (!fallbackOk) {
        setIsTestingVoice(false);
        setTestStatus(payload.error_detail || "No speech output available on this browser.");
      }
    } catch {
      setIsTestingVoice(false);
      setTestStatus("Failed to reach AWY backend voice service.");
    }
  };

  const handleSave = () => {
    setSelectedMicDeviceId(selectedMic);
    saveStoredVoicePrefs({
      speechRate,
      speechPitch,
      preferAgentSdk,
    });
    micMonitorRef.current?.stop();
    micMonitorRef.current = null;
    setMicTesting(false);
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
          {/* Live ElevenLabs Provider Status */}
          <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4 space-y-2">
            <div className="flex items-center justify-between">
              <span className="font-bold text-slate-900">ElevenLabs Provider Diagnostics</span>
              <span
                className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold ${
                  diagnostics?.ready_for_tts && diagnostics?.ready_for_agent_sdk
                    ? "bg-emerald-100 text-emerald-800"
                    : "bg-amber-100 text-amber-800"
                }`}
              >
                {loadingVerify
                  ? "Verifying..."
                  : diagnostics?.ready_for_tts && diagnostics?.ready_for_agent_sdk
                    ? "Agent SDK + TTS Active"
                    : diagnostics?.configured
                      ? `Fallback Active (${diagnostics.tts_status})`
                      : "Unconfigured"}
              </span>
            </div>

            {diagnostics && (
              <div className="grid grid-cols-2 gap-1.5 text-[11px] text-slate-600">
                <div>
                  <span className="font-semibold text-slate-800">Voice:</span>{" "}
                  <span className="font-mono">{diagnostics.voice_id}</span>
                </div>
                <div>
                  <span className="font-semibold text-slate-800">Model:</span>{" "}
                  <span className="font-mono">{diagnostics.model_id}</span>
                </div>
                <div>
                  <span className="font-semibold text-slate-800">Agent:</span>{" "}
                  <span className="font-mono">{diagnostics.agent_id || "—"}</span>
                </div>
                <div>
                  <span className="font-semibold text-slate-800">TTS / ConvAI:</span>{" "}
                  {diagnostics.tts_status} / {diagnostics.convai_status}
                </div>
              </div>
            )}

            {diagnostics?.message && (
              <p className="text-[11px] text-slate-700">{diagnostics.message}</p>
            )}

            <div className="flex items-center justify-between border-t border-slate-200 pt-2">
              <label className="flex items-center gap-2 text-[11px] font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={preferAgentSdk}
                  onChange={(e) => setPreferAgentSdk(e.target.checked)}
                />
                Prefer ElevenLabs Live Agent SDK when available
              </label>
              <button
                type="button"
                onClick={() => void handleTestVoice()}
                disabled={isTestingVoice}
                className="rounded-xl bg-indigo-600 px-3 py-1.5 text-[11px] font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                {isTestingVoice ? "Speaking..." : "Test Speaker Output"}
              </button>
            </div>
            {testStatus && <p className="text-[11px] font-medium text-indigo-700">{testStatus}</p>}
          </div>

          {/* Microphone Input Device & Live Level Check */}
          <div className="rounded-2xl border border-slate-200 bg-white p-4 space-y-2.5">
            <div className="flex items-center justify-between">
              <label className="font-semibold text-slate-800">Microphone Input Device</label>
              <button
                type="button"
                onClick={() => void handleToggleMicTest()}
                className={`rounded-lg px-2.5 py-1 text-[11px] font-semibold ${
                  micTesting
                    ? "bg-rose-600 text-white"
                    : "border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                }`}
              >
                {micTesting ? "Stop Mic Test" : "Test Microphone"}
              </button>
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

          {/* Rate & Pitch Sliders */}
          <div className="grid grid-cols-2 gap-4">
            <div>
              <div className="mb-1 flex items-center justify-between">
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
                className="w-full accent-indigo-600"
              />
            </div>
            <div>
              <div className="mb-1 flex items-center justify-between">
                <label className="font-semibold text-slate-800">Pitch</label>
                <span className="text-slate-500">{speechPitch.toFixed(1)}</span>
              </div>
              <input
                type="range"
                min="0.8"
                max="1.2"
                step="0.05"
                value={speechPitch}
                onChange={(e) => setSpeechPitch(parseFloat(e.target.value))}
                className="w-full accent-indigo-600"
              />
            </div>
          </div>
        </div>

        <div className="mt-6 flex justify-end space-x-2">
          <button
            type="button"
            onClick={handleSave}
            className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
          >
            Save &amp; Apply
          </button>
        </div>
      </div>
    </div>
  );
};
