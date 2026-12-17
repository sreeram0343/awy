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
  const [config, setConfig] = useState<ElevenLabsConfig | null>(null);
  const [message, setMessage] = useState("");
  const audio = React.useRef<HTMLAudioElement | null>(null);
  const request = React.useRef<AbortController | null>(null);
  useEffect(() => {
    if (!isOpen) return;
    const controller = new AbortController();
    request.current = controller;
    fetch(API_V1_BASE + "/voice/elevenlabs/config", {signal: controller.signal})
      .then(r => r.json()).then(({data}) => { setConfig(data); setMessage(data.message); })
      .catch(error => { if (!controller.signal.aborted) setMessage(String(error)); });
    return () => { controller.abort(); audio.current?.pause(); };
  }, [isOpen]);

  async function preview() {
    const signal = request.current?.signal;
    audio.current?.pause();
    setMessage("Generating preview…");
    try {
      const response = await fetch(API_V1_BASE + "/voice/elevenlabs/tts", {
        method: "POST", signal, headers: {"Content-Type":"application/json"},
        body: JSON.stringify({text: language === "ml" ? "നമസ്കാരം, എങ്ങനെ സഹായിക്കാം?" : "Hello, how can I help you today?"})
      });
      const {data, detail} = await response.json();
      if (!data?.audio_base64 || data.provider !== "elevenlabs") throw new Error(data?.error_detail || detail || "Missing ElevenLabs audio");
      if (signal?.aborted) return;
      const player = new Audio("data:audio/mpeg;base64," + data.audio_base64);
      audio.current = player;
      await player.play();
      setMessage("Playing ElevenLabs preview");
      player.onended = () => setMessage("Preview complete");
    } catch (error) { if (!signal?.aborted) setMessage(String(error)); }
  }

  if (!isOpen) return null;
  return <div className="fixed inset-0 z-50 grid place-items-center bg-black/40 backdrop-blur-xs animate-awy-fade">
    <section role="dialog" aria-label="Voice settings" className="max-w-sm space-y-4 rounded-2xl border border-slate-200 bg-white p-6 text-slate-900 shadow-2xl animate-awy-modal">
      <h2 className="font-bold">ElevenLabs voice</h2>
      <p role="status" className="text-sm">{message}</p>
      <select aria-label="Language" value={language} onChange={event => setLanguage(event.target.value as "en" | "ml")}>
        <option value="en">English</option><option value="ml">മലയാളം</option>
      </select>
      <div className="flex justify-between">
        <button disabled={!config?.has_api_key || !config.voice_id} onClick={preview}>Test voice</button>
        <button onClick={onClose}>Close</button>
      </div>
    </section>
  </div>;
};
