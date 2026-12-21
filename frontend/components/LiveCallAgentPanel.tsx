"use client";

import React, { useEffect, useState } from "react";
import type { VoiceLifecycleState } from "./AutomotiveAssistant";
import { VoiceIcon } from "./AwyIcons";

interface LiveCallAgentPanelProps {
  inCall: boolean;
  voiceState: VoiceLifecycleState;
  language: "en" | "ml";
  isMuted: boolean;
  interimTranscript: string;

  getOutputLevel?: () => number;
  onToggleMute: () => void;
  onInterrupt: () => void;
  onEndCall: () => void;
}

const BAR_WEIGHTS = [0.45, 0.72, 0.9, 0.62, 1, 0.78, 0.54, 0.88, 0.96, 0.66, 0.82, 0.5, 0.74, 0.92, 0.6, 0.42];

export const LiveCallAgentPanel: React.FC<LiveCallAgentPanelProps> = ({
  inCall,
  voiceState,
  language,
  isMuted,
  interimTranscript,

  getOutputLevel,
  onToggleMute,
  onInterrupt,
  onEndCall,
}) => {
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [energy, setEnergy] = useState(0.15);

  useEffect(() => {
    if (!inCall) return;
    const interval = window.setInterval(() => {
      setElapsedSeconds((prev) => prev + 1);
    }, 1000);
    return () => {
      window.clearInterval(interval);
      setElapsedSeconds(0);
    };
  }, [inCall]);

  useEffect(() => {
    if (!inCall) return;
    let rafId = 0;
    const tick = () => {
      setEnergy(Math.min(1, getOutputLevel?.() ?? 0));
      rafId = window.requestAnimationFrame(tick);
    };
    rafId = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(rafId);
  }, [getOutputLevel, inCall, voiceState]);

  if (!inCall) return null;

  const mins = String(Math.floor(elapsedSeconds / 60)).padStart(2, "0");
  const secs = String(elapsedSeconds % 60).padStart(2, "0");

  const statusLabel: Record<VoiceLifecycleState, string> = {
    Ready: language === "ml" ? "തയ്യാറാണ്" : "Ready",
    Connecting: language === "ml" ? "ബന്ധിപ്പിക്കുന്നു..." : "Connecting live channel...",
    Listening: language === "ml" ? "കേൾക്കുന്നു — സംസാരിക്കാം" : "Listening — speak naturally",
    Processing: language === "ml" ? "പരിശോധിക്കുന്നു..." : "Thinking…",
    Speaking: language === "ml" ? "AWY സംസാരിക്കുന്നു" : "AWY is speaking",
    Interrupted: language === "ml" ? "തടസ്സപ്പെടുത്തി" : "Interrupted",
    Error: language === "ml" ? "പിശക് സംഭവിച്ചു" : "Connection issue",
  };

  return (
    <section
      aria-label="Live Call Agent Interface"
      className="mb-2 flex flex-wrap items-center justify-between gap-2 rounded-2xl bg-slate-900 px-3 py-2 text-white"
    >
      <div className="flex items-center gap-3">
        <VoiceIcon className="h-5 w-5 text-emerald-300" />
        <div>
          <div className="flex items-center gap-2 text-sm font-semibold">
            <span role="status">{statusLabel[voiceState]}</span>
            <span className="font-mono text-xs text-slate-300">{mins}:{secs}</span>
          </div>
          <div className="text-xs text-indigo-100">
            {interimTranscript || (language === "ml" ? "ഇടയ്ക്ക് സംസാരിക്കാം" : "Speak anytime to interrupt")}
          </div>
        </div>
        <div className="flex h-8 items-center gap-0.5" aria-hidden="true">
          {BAR_WEIGHTS.map((weight, index) => (
            <span key={index} className="w-1 rounded-full bg-emerald-300"
              style={{height: 3 + 28 * weight * energy}} />
          ))}
        </div>
      </div>
        {/* Call Controls */}
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onToggleMute}
            aria-label={isMuted ? "Unmute live call audio" : "Mute live call audio"}
            className={`rounded-xl border px-3.5 py-2 text-xs font-semibold transition-smooth ${
              isMuted
                ? "border-amber-400/50 bg-amber-500/20 text-amber-200 hover:bg-amber-500/30"
                : "border-white/20 bg-white/10 text-white hover:bg-white/20"
            }`}
          >
            {isMuted ? "Unmute" : "Mute"}
          </button>

          {(voiceState === "Speaking" || voiceState === "Processing") && (
            <button
              type="button"
              onClick={onInterrupt}
              className="rounded-xl border border-indigo-400/40 bg-indigo-500/25 px-3.5 py-2 text-xs font-semibold text-indigo-100 transition-smooth hover:bg-indigo-500/40"
            >
              Interrupt
            </button>
          )}

          <button
            type="button"
            onClick={onEndCall}
            aria-label="Hang up live call"
            className="rounded-xl bg-rose-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition-smooth hover:bg-rose-700"
          >
            Hang up
          </button>
        </div>
    </section>
  );
};
