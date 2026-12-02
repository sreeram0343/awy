"use client";

import React from "react";

interface HelpModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const HelpModal: React.FC<HelpModalProps> = ({ isOpen, onClose }) => {
  if (!isOpen) return null;

  const shortcuts = [
    { key: "⌘ K / Ctrl K", action: "Open Quick Command Palette" },
    { key: "Spacebar (hold)", action: "Push to talk voice input" },
    { key: "Esc", action: "Close modal / Cancel voice speech" },
    { key: "Tab", action: "Navigate interactive controls" },
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div onClick={onClose} className="fixed inset-0 bg-slate-900/30 backdrop-blur-xs" />

      <div className="relative w-full max-w-md rounded-3xl border border-slate-200 bg-white p-6 shadow-2xl z-10 animate-in fade-in zoom-in-95 duration-150">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <h3 className="text-base font-bold text-slate-900">AWY Assistant Guide & Shortcuts</h3>
          <button
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            ✕
          </button>
        </div>

        <div className="mt-4 space-y-4 text-xs text-slate-700">
          <div>
            <h4 className="font-bold text-slate-900 mb-2">Keyboard Shortcuts</h4>
            <div className="space-y-1.5">
              {shortcuts.map((s, idx) => (
                <div key={idx} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2">
                  <span className="text-slate-600">{s.action}</span>
                  <kbd className="rounded border border-slate-200 bg-white px-2 py-0.5 font-mono text-[11px] font-semibold text-slate-700 shadow-2xs">
                    {s.key}
                  </kbd>
                </div>
              ))}
            </div>
          </div>

          <div>
            <h4 className="font-bold text-slate-900 mb-1">About AWY (Agent With You)</h4>
            <p className="text-slate-500 leading-relaxed">
              AWY is a voice-first autonomous AI platform with human-like conversation,
              persistent vector memory, multi-agent tool execution, and native English-Malayalam support.
            </p>
          </div>

          <div className="rounded-xl border border-blue-200 bg-blue-50/60 p-3">
            <span className="font-semibold text-blue-900">Need direct API docs?</span>
            <p className="mt-0.5 text-blue-700 text-[11px]">
              Access FastAPI Swagger at <code className="font-mono">/api/v1/docs</code>
            </p>
          </div>
        </div>

        <div className="mt-6 flex justify-end">
          <button
            onClick={onClose}
            className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-slate-800"
          >
            Got it
          </button>
        </div>
      </div>
    </div>
  );
};
