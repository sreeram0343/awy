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
  lastAssistantText?: string;
  activeTool?: string | null;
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
  lastAssistantText,
  activeTool,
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
    let phase = 0;
    const tick = () => {
      phase += 0.14;
      const liveLevel = getOutputLevel ? getOutputLevel() : 0;
      const fallbackLevel =
        voiceState === "Speaking"
          ? 0.55 + Math.sin(phase) * 0.25
          : voiceState === "Listening"
          ? 0.26 + Math.sin(phase * 0.8) * 0.12
          : voiceState === "Processing"
          ? 0.35 + Math.cos(phase * 1.4) * 0.15
          : 0.12;
      setEnergy(Math.max(0.12, Math.min(1, liveLevel > 0.05 ? liveLevel : fallbackLevel)));
      rafId = window.requestAnimationFrame(tick);
    };
    rafId = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(rafId);
  }, [getOutputLevel, inCall, voiceState]);

  if (!inCall) return null;

  const mins = String(Math.floor(elapsedSeconds / 60)).padStart(2, "0");
  const secs = String(elapsedSeconds % 60).padStart(2, "0");

  const ringTheme: Record<VoiceLifecycleState, string> = {
    Ready: "from-slate-500 to-slate-700 ring-slate-200",
    Connecting: "from-amber-500 to-orange-500 ring-amber-200",
    Listening: "from-indigo-600 to-blue-600 ring-indigo-200",
    Processing: "from-blue-600 to-cyan-600 ring-blue-200",
    Speaking: "from-emerald-500 to-teal-600 ring-emerald-200",
    Interrupted: "from-slate-500 to-slate-600 ring-slate-200",
    Error: "from-rose-500 to-red-600 ring-rose-200",
  };

  const statusLabel: Record<VoiceLifecycleState, string> = {
    Ready: language === "ml" ? "തയ്യാറാണ്" : "Ready",
    Connecting: language === "ml" ? "ബന്ധിപ്പിക്കുന്നു..." : "Connecting live channel...",
    Listening: language === "ml" ? "കേൾക്കുന്നു — സംസാരിക്കാം" : "Listening — speak naturally",
    Processing: language === "ml" ? "പരിശോധിക്കുന്നു..." : "Thinking & checking grounded data...",
    Speaking: language === "ml" ? "AWY സംസാരിക്കുന്നു" : "AWY is speaking",
    Interrupted: language === "ml" ? "തടസ്സപ്പെടുത്തി" : "Interrupted",
    Error: language === "ml" ? "പിശക് സംഭവിച്ചു" : "Connection issue",
  };

  return (
    <section
      aria-label="Live Call Agent Interface"
      className="mt-4 overflow-hidden rounded-3xl border border-indigo-200/80 bg-gradient-to-br from-slate-900 via-slate-900 to-indigo-950 p-5 text-white shadow-xl animate-awy-modal"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <span className="inline-flex h-2.5 w-2.5 rounded-full bg-emerald-400 animate-pulse" />
          <span className="text-xs font-semibold uppercase tracking-wider text-indigo-200">
            Live Voice Call • {language === "ml" ? "മലയാളം" : "English"}
          </span>
          <span className="rounded-full bg-white/10 px-2.5 py-0.5 font-mono text-[11px] text-slate-200">
            {mins}:{secs}
          </span>
        </div>

        <div className="flex items-center gap-2">
          {activeTool && (
            <span className="rounded-full border border-cyan-400/30 bg-cyan-500/15 px-2.5 py-0.5 text-[11px] font-medium text-cyan-200">
              Tool: {activeTool}
            </span>
          )}
          <span className="rounded-full bg-white/10 px-2.5 py-0.5 text-[11px] font-semibold text-white">
            {statusLabel[voiceState]}
          </span>
        </div>
      </div>

      <div className="mt-5 flex flex-col items-center gap-5 sm:flex-row sm:items-center sm:justify-between">
        {/* Reactive Voice Orb + Equalizer */}
        <div className="flex items-center gap-5">
          <div className="relative flex h-20 w-20 shrink-0 items-center justify-center">
            {(voiceState === "Listening" || voiceState === "Speaking") && (
              <span className="absolute inset-0 rounded-full bg-indigo-400/30 animate-awy-ripple" />
            )}
            <div
              className={`relative flex h-16 w-16 items-center justify-center rounded-full bg-gradient-to-br ${ringTheme[voiceState]} shadow-lg ring-4 transition-smooth animate-awy-orb`}
              style={{
                transform: `scale(${1 + energy * 0.12})`,
              }}
            >
              <VoiceIcon className="h-7 w-7 text-white" />
            </div>
          </div>

          <div className="space-y-2">
            <div className="flex h-10 items-end gap-1" aria-hidden="true">
              {BAR_WEIGHTS.map((w, idx) => {
                const wave = Math.sin(idx * 0.7 + energy * 8) * 0.25 + 0.75;
                const heightPct = Math.round(Math.max(18, Math.min(100, energy * w * wave * 115)));
                return (
                  <span
                    key={idx}
                    className={`w-1.5 rounded-full transition-all duration-100 ${
                      voiceState === "Speaking"
                        ? "bg-emerald-400"
                        : voiceState === "Processing"
                        ? "bg-cyan-400"
                        : "bg-indigo-400"
                    }`}
                    style={{ height: `${heightPct}%` }}
                  />
                );
              })}
            </div>
            <p className="max-w-md text-xs text-slate-300">
              {interimTranscript ? (
                <span className="text-indigo-200">
                  &ldquo;{interimTranscript}&rdquo;
                </span>
              ) : voiceState === "Speaking" ? (
                <span className="text-emerald-200">
                  {language === "ml"
                    ? "AWY മറുപടി വായിക്കുന്നു — ഇടപെടാൻ Interrupt അമർത്തൂ."
                    : "AWY is speaking — tap Interrupt anytime to respond."}
                </span>
              ) : voiceState === "Processing" ? (
                <span className="text-cyan-200">
                  {language === "ml"
                    ? "നിങ്ങളുടെ മറുപടി തയ്യാറാക്കുന്നു..."
                    : "Preparing grounded automotive response..."}
                </span>
              ) : (
                <span>
                  {language === "ml"
                    ? "വാഹന ആവശ്യങ്ങൾ അല്ലെങ്കിൽ ബജറ്റ് സംസാരിക്കൂ."
                    : "Speak your budget, vehicle type, or EMI question."}
                </span>
              )}
            </p>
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
      </div>
    </section>
  );
};
