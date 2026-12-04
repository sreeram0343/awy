"use client";

import React, { useState, useEffect } from "react";
import { SearchIcon, CarIcon, CompareIcon, DocumentIcon, CheckIcon, SettingsIcon } from "./AwyIcons";
import type { NavTab } from "./Sidebar";

interface CommandPaletteProps {
  isOpen: boolean;
  onClose: () => void;
  onSelectPrompt: (prompt: string) => void;
  onNavigate: (tab: NavTab) => void;
}

export const CommandPalette: React.FC<CommandPaletteProps> = ({
  isOpen,
  onClose,
  onSelectPrompt,
  onNavigate,
}) => {
  const [query, setQuery] = useState("");

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === "k") {
        e.preventDefault();
        if (isOpen) onClose();
      }
      if (e.key === "Escape" && isOpen) {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const quickActions = [
    {
      label: "Find automatic cars under ₹15 lakh",
      desc: "Vehicle Discovery • Budget & safety filtered",
      prompt: "Find automatic cars under ₹15 lakh.",
      icon: CarIcon,
    },
    {
      label: "Compare two vehicles",
      desc: "Side-by-side verified specifications",
      prompt: "Compare Tata Nexon and Hyundai Creta",
      icon: CompareIcon,
    },
    {
      label: "Calculate my monthly EMI",
      desc: "Deterministic on-road & reducing-balance calculator",
      tab: "finance" as NavTab,
      icon: DocumentIcon,
    },
    {
      label: "Find suitable electric vehicles",
      desc: "EV range, charging, and pricing",
      prompt: "Find suitable electric vehicles.",
      icon: CarIcon,
    },
    {
      label: "Arrange a test drive",
      desc: "Check dealership slot availability",
      tab: "test_drives" as NavTab,
      icon: CheckIcon,
    },
    {
      label: "When should I service my vehicle?",
      desc: "Ownership Support • Verified service schedule & warranty",
      prompt: "When should I service my vehicle?",
      icon: CarIcon,
    },
    {
      label: "Help me resolve a service complaint",
      desc: "Customer Resolution • Persistent complaint & staff escalation",
      tab: "ownership_support" as NavTab,
      icon: CheckIcon,
    },
    {
      label: "Manage preferences & privacy",
      desc: "Consent controls, saved preferences, and memory deletion",
      tab: "settings" as NavTab,
      icon: SettingsIcon,
    },
  ];

  const filtered = quickActions.filter(
    (a) =>
      a.label.toLowerCase().includes(query.toLowerCase()) ||
      a.desc.toLowerCase().includes(query.toLowerCase())
  );

  const handleExecute = (action: (typeof quickActions)[0]) => {
    if (action.prompt) {
      onSelectPrompt(action.prompt);
    } else if (action.tab) {
      onNavigate(action.tab);
    }
    onClose();
  };

  const handleCustomSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    onSelectPrompt(query.trim());
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-20 px-4">
      <div
        onClick={onClose}
        className="fixed inset-0 bg-slate-900/30 backdrop-blur-xs"
      />

      <div className="relative z-10 w-full max-w-xl overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl">
        <form onSubmit={handleCustomSubmit} className="flex items-center border-b border-slate-200 px-4 py-3">
          <SearchIcon className="mr-3 h-5 w-5 text-slate-400" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask AWY about cars, motorcycles, EMI, or test drives..."
            className="w-full text-sm text-slate-900 placeholder-slate-400 focus:outline-hidden"
            autoFocus
          />
          <button
            type="button"
            onClick={onClose}
            className="rounded-md border border-slate-200 bg-slate-50 px-1.5 py-0.5 text-[11px] font-semibold text-slate-500 hover:bg-slate-100"
          >
            ESC
          </button>
        </form>

        <div className="max-h-80 overflow-y-auto p-2 space-y-1">
          <div className="px-3 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Automotive Quick Actions
          </div>
          {filtered.map((item, idx) => {
            const Icon = item.icon;
            return (
              <button
                key={idx}
                type="button"
                onClick={() => handleExecute(item)}
                className="flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-xs hover:bg-indigo-50/70 transition"
              >
                <span className="flex items-center space-x-3">
                  <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-slate-100 text-slate-600">
                    <Icon className="h-4 w-4" />
                  </span>
                  <span>
                    <span className="block font-semibold text-slate-800">{item.label}</span>
                    <span className="block text-[11px] text-slate-400">{item.desc}</span>
                  </span>
                </span>
                <span className="text-[11px] text-slate-400 font-medium">↵</span>
              </button>
            );
          })}
        </div>

        {query.trim() && (
          <div className="flex items-center justify-between border-t border-slate-100 bg-slate-50 px-4 py-2.5 text-xs text-slate-600">
            <span>
              Press Enter to ask AWY: <strong>&ldquo;{query}&rdquo;</strong>
            </span>
            <span className="rounded bg-indigo-600 px-2 py-0.5 text-[10px] font-semibold text-white">
              Ask AWY
            </span>
          </div>
        )}
      </div>
    </div>
  );
};
