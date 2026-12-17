"use client";

import React, { useState, useEffect } from "react";
import { API_V1_BASE } from "../lib/api";
import { speakWithBrowserVoice, stopBrowserSpeech } from "../lib/voiceAudio";

interface VoiceSettingsModalProps {
  isOpen: boolean;
  onClose: () => void;
  language: "en" | "ml";
  setLanguage: (lang: "en" | "ml") => void;
}

interface ElevenLabsConfig {
  has_api_key: boolean;
  voice_id: string | null;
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
  const [config, setConfig] = useState<ElevenLabsConfig | null>(null);
  const [message, setMessage] = useState("");
  const audio = React.useRef<HTMLAudioElement | null>(null);
  const request = React.useRef<AbortController | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    const controller = new AbortController();
    request.current = controller;
    fetch(API_V1_BASE + "/voice/elevenlabs/config", { signal: controller.signal })
      .then((r) => r.json())
      .then(({ data }) => {
        setConfig(data);
        setMessage(
          data.has_api_key && data.voice_id
            ? data.message
            : "Browser Voice fallback is active locally. Configure ELEVENLABS_API_KEY & ELEVENLABS_VOICE_ID for cloud neural voice."
        );
      })
      .catch((error) => {
        if (!controller.signal.aborted) setMessage(String(error));
      });
    return () => {
      controller.abort();
      audio.current?.pause();
      stopBrowserSpeech();
    };
  }, [isOpen]);

  async function preview() {
    const signal = request.current?.signal;
    audio.current?.pause();
    stopBrowserSpeech();
    const sampleText =
      language === "ml"
        ? "നമസ്കാരം, ഞാൻ AWY ആണ്. നിങ്ങളുടെ വാഹന യാത്രയിൽ എങ്ങനെ സഹായിക്കാം?"
        : "Hi there! I am AWY, your automotive advisor. How can I help with your vehicle journey today?";

    if (!config?.has_api_key || !config?.voice_id) {
      const started = speakWithBrowserVoice(sampleText, language, {
        onStart: () => setMessage("Playing browser voice preview..."),
        onEnd: () => setMessage("Browser voice preview complete."),
        onError: () => setMessage("Browser speech preview could not play in this environment."),
      });
      if (!started) {
        setMessage("Speech synthesis is unavailable in this browser.");
      }
      return;
    }

    setMessage("Generating ElevenLabs preview...");
    try {
      const response = await fetch(API_V1_BASE + "/voice/elevenlabs/tts", {
        method: "POST",
        signal,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: sampleText }),
      });
      const { data, detail } = await response.json();
      if (!data?.audio_base64 || data.provider !== "elevenlabs") {
        throw new Error(data?.error_detail || detail || "Missing ElevenLabs audio");
      }
      if (signal?.aborted) return;
      const player = new Audio("data:audio/mpeg;base64," + data.audio_base64);
      audio.current = player;
      await player.play();
      setMessage("Playing ElevenLabs preview");
      player.onended = () => setMessage("Preview complete");
    } catch (error) {
      if (!signal?.aborted) {
        const started = speakWithBrowserVoice(sampleText, language, {
          onStart: () => setMessage("ElevenLabs unavailable — playing browser voice preview..."),
          onEnd: () => setMessage("Browser voice preview complete."),
        });
        if (!started) setMessage(String(error));
      }
    }
  }

  if (!isOpen) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        onClick={onClose}
        className="fixed inset-0 bg-slate-900/35 backdrop-blur-xs"
      />
      <section
        role="dialog"
        aria-modal="true"
        aria-label="Voice settings"
        className="relative z-10 w-full max-w-md space-y-4 rounded-2xl border border-slate-200 bg-white p-6 text-slate-900 shadow-2xl"
      >
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div>
            <h2 className="text-base font-bold text-slate-900">Voice &amp; Audio Settings</h2>
            <p className="text-[11px] text-slate-500">
              {config?.has_api_key && config?.voice_id
                ? "ElevenLabs Neural Voice Connected"
                : "Local Browser Voice Active"}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close voice settings"
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            ✕
          </button>
        </div>

        <p role="status" className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700">
          {message || "Loading voice configuration..."}
        </p>

        <div>
          <label htmlFor="voice-modal-lang" className="mb-1 block text-xs font-semibold text-slate-700">
            Spoken Language
          </label>
          <select
            id="voice-modal-lang"
            aria-label="Language"
            value={language}
            onChange={(event) => setLanguage(event.target.value as "en" | "ml")}
            className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-800"
          >
            <option value="en">English (India)</option>
            <option value="ml">മലയാളം (Malayalam)</option>
          </select>
        </div>

        <div className="flex items-center justify-between pt-2">
          <button
            type="button"
            onClick={() => void preview()}
            className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white transition-smooth hover:bg-indigo-700"
          >
            Test voice
          </button>
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 transition-smooth hover:bg-slate-50"
          >
            Close
          </button>
        </div>
      </section>
    </div>
  );
};
