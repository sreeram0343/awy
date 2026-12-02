"use client";

import React, { useState, useRef, useEffect } from "react";
import Image from "next/image";
import { AwyLogo } from "./AwyIcons";
import { TranscriptItem } from "./CentralVoiceWorkspace";

interface LiveTranscriptProps {
  messages: TranscriptItem[];
  onClear: () => void;
  onSendMessage: (text: string) => void;
  language: "en" | "ml";
}

export const LiveTranscript: React.FC<LiveTranscriptProps> = ({
  messages,
  onClear,
  onSendMessage,
  language,
}) => {
  const [inputText, setInputText] = useState("");
  const [isExpanded, setIsExpanded] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputText.trim()) return;
    onSendMessage(inputText.trim());
    setInputText("");
  };

  return (
    <div
      className={`flex flex-col justify-between rounded-3xl border border-slate-200/80 bg-white p-5 shadow-xs transition-all duration-200 ${
        isExpanded ? "min-h-[460px]" : "min-h-[290px]"
      }`}
    >
      {/* Header Row: Live Transcript & Clear / Expand */}
      <div className="flex items-center justify-between border-b border-slate-100 pb-3">
        <div className="flex items-center space-x-2">
          <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
          <h3 className="text-sm font-semibold text-slate-900 tracking-tight">
            Live Transcript
          </h3>
        </div>

        <div className="flex items-center space-x-2 text-xs">
          <button
            onClick={() => setIsExpanded(!isExpanded)}
            className="flex items-center space-x-1 rounded-lg px-2 py-1 text-slate-500 hover:bg-slate-50 hover:text-slate-800 transition"
            title={isExpanded ? "Collapse view" : "Expand view"}
          >
            <svg className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M4 8V4m0 0h4M4 4l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4" />
            </svg>
          </button>

          <button
            onClick={onClear}
            className="flex items-center space-x-1 rounded-lg px-2 py-1 text-slate-500 hover:bg-slate-50 hover:text-red-600 transition"
          >
            <svg className="h-3.5 w-3.5 text-slate-400 hover:text-red-500" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
            </svg>
            <span>Clear</span>
          </button>
        </div>
      </div>

      {/* Transcript Messages List */}
      <div
        className={`flex-1 overflow-y-auto py-3 space-y-4 pr-1 ${
          isExpanded ? "max-h-[380px]" : "max-h-[220px]"
        }`}
      >
        {messages.length === 0 ? (
          <div className="flex h-36 flex-col items-center justify-center text-center text-xs text-slate-400">
            <p>No transcript entries yet.</p>
            <p className="mt-1">Speak into the voice orb or type below to begin.</p>
          </div>
        ) : (
          messages.map((item) => (
            <div key={item.id} className="flex items-start space-x-3 text-xs sm:text-sm">
              {/* Avatar: Rohan photo for user, AWY logo for agent */}
              {item.sender === "user" ? (
                <div className="relative mt-0.5 h-8 w-8 shrink-0 overflow-hidden rounded-full ring-1 ring-slate-200">
                  <Image
                    src="/rohan.jpg"
                    alt="Rohan"
                    width={32}
                    height={32}
                    className="h-full w-full object-cover"
                  />
                </div>
              ) : (
                <div className="flex mt-0.5 h-8 w-8 shrink-0 items-center justify-center rounded-full border border-blue-200/70 bg-blue-50/70 p-1">
                  <AwyLogo className="h-full w-full" />
                </div>
              )}

              {/* Message Bubble + Timestamp */}
              <div className="flex-1 max-w-2xl">
                <div className="rounded-2xl border border-slate-200/70 bg-slate-50/70 px-4 py-2.5 text-slate-800 shadow-2xs leading-relaxed">
                  <p>{item.text}</p>

                  {/* Tool execution indicator if available */}
                  {item.toolTrace && (
                    <div className="mt-2 flex items-center space-x-2 text-[10px] text-blue-600 font-medium border-t border-slate-200/60 pt-1.5">
                      <span className="flex h-1.5 w-1.5 rounded-full bg-blue-600" />
                      <span>Executed tool: {item.toolTrace.tool_name}</span>
                      <span className="text-slate-400">•</span>
                      <span className="text-slate-500">{item.toolTrace.latency_ms}ms</span>
                    </div>
                  )}
                </div>

                <span className="ml-1 mt-1 block text-[11px] text-slate-400 font-normal">
                  {item.timestamp}
                </span>
              </div>
            </div>
          ))
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Quick Input Bar */}
      <form onSubmit={handleSubmit} className="mt-2 flex items-center space-x-2 border-t border-slate-100 pt-2.5">
        <input
          type="text"
          value={inputText}
          onChange={(e) => setInputText(e.target.value)}
          placeholder={
            language === "ml"
              ? "ഒരു ചോദ്യം ടൈപ്പ് ചെയ്യുക അല്ലെങ്കിൽ സംസാരിക്കുക..."
              : "Type a prompt or speak naturally..."
          }
          className="flex-1 rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2 text-xs text-slate-800 placeholder-slate-400 focus:border-blue-500 focus:bg-white focus:outline-hidden transition"
        />
        <button
          type="submit"
          disabled={!inputText.trim()}
          className="flex h-8 w-8 items-center justify-center rounded-xl bg-blue-600 text-white shadow-2xs hover:bg-blue-700 disabled:opacity-40 transition"
          aria-label="Send query"
        >
          <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M14 5l7 7m0 0l-7 7m7-7H3" />
          </svg>
        </button>
      </form>
    </div>
  );
};
