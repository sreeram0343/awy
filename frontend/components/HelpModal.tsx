"use client";

import React from "react";

interface HelpModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const HelpModal: React.FC<HelpModalProps> = ({ isOpen, onClose }) => {
  if (!isOpen) return null;

  const shortcuts = [
    { key: "⌘ K / Ctrl K", action: "Open Quick Automotive Search" },
    { key: "Esc", action: "Close modal / Cancel voice playback" },
    { key: "Tab", action: "Navigate interactive controls" },
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div onClick={onClose} className="fixed inset-0 bg-slate-900/30 backdrop-blur-xs animate-awy-fade" />

      <div className="relative z-10 w-full max-w-md rounded-3xl border border-slate-200 bg-white p-6 shadow-2xl animate-awy-modal">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <h3 className="text-base font-bold text-slate-900">AWY Automotive Guide</h3>
          <button
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
            aria-label="Close help dialog"
          >
            ✕
          </button>
        </div>

        <div className="mt-4 space-y-4 text-xs text-slate-700">
          <div>
            <h4 className="mb-2 font-bold text-slate-900">Keyboard Shortcuts</h4>
            <div className="space-y-1.5">
              {shortcuts.map((s, idx) => (
                <div key={idx} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2">
                  <span className="text-slate-600">{s.action}</span>
                  <kbd className="rounded border border-slate-200 bg-white px-2 py-0.5 font-mono text-[11px] font-semibold text-slate-700">
                    {s.key}
                  </kbd>
                </div>
              ))}
            </div>
          </div>

          <div>
            <h4 className="mb-1 font-bold text-slate-900">About AWY — Agent With You</h4>
            <p className="text-slate-500 leading-relaxed">
              AWY is a voice-first automotive consultant for Indian car and motorcycle buyers,
              supporting English and Malayalam vehicle discovery, side-by-side comparisons,
              indicative on-road and EMI calculations, and consented test-drive coordination.
            </p>
          </div>
        </div>

        <div className="mt-6 flex justify-end">
          <button
            onClick={onClose}
            className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
          >
            Got it
          </button>
        </div>
      </div>
    </div>
  );
};
