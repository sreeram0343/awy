"use client";

import React, { useState, useEffect } from "react";
import { SearchIcon, VoiceIcon, TasksIcon, MemoryIcon, AgentsIcon } from "./AwyIcons";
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
        if (isOpen) {
          onClose();
        } else {
          // open handled by parent
        }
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
      label: "Check tomorrow's schedule",
      desc: "Personal Assistant • Calendar sync",
      prompt: "Can you check my schedule for tomorrow and prepare a summary?",
      icon: SearchIcon,
    },
    {
      label: "Plan my college project",
      desc: "Planning Agent • Milestone graph",
      prompt: "Plan my college project",
      icon: TasksIcon,
    },
    {
      label: "Summarize this research paper",
      desc: "Research Agent • Dense visual token synthesis",
      prompt: "Summarize this research paper",
      icon: SearchIcon,
    },
    {
      label: "Show me GitHub issues",
      desc: "Dev Assistant • sreeram0343/Evo-Adapt",
      prompt: "Show me GitHub issues",
      icon: AgentsIcon,
    },
    {
      label: "Switch to Voice Mode",
      desc: "Activate hands-free speech synthesis",
      tab: "voice" as NavTab,
      icon: VoiceIcon,
    },
    {
      label: "Inspect Persistent Memory",
      desc: "Qdrant vector context and facts",
      tab: "memory" as NavTab,
      icon: MemoryIcon,
    },
  ];

  const filtered = quickActions.filter((a) =>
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
      {/* Backdrop */}
      <div
        onClick={onClose}
        className="fixed inset-0 bg-slate-900/30 backdrop-blur-xs transition-opacity"
      />

      {/* Palette Modal */}
      <div className="relative w-full max-w-xl rounded-2xl border border-slate-200 bg-white shadow-2xl overflow-hidden z-10 animate-in fade-in zoom-in-95 duration-150">
        <form onSubmit={handleCustomSubmit} className="flex items-center border-b border-slate-200 px-4 py-3">
          <SearchIcon className="h-5 w-5 text-slate-400 mr-3" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask AWY anything, search commands, or jump to..."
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
            Suggested Actions
          </div>
          {filtered.map((item, idx) => {
            const Icon = item.icon;
            return (
              <div
                key={idx}
                onClick={() => handleExecute(item)}
                className="flex items-center justify-between rounded-xl px-3 py-2 text-xs hover:bg-blue-50/70 hover:text-blue-900 cursor-pointer transition"
              >
                <div className="flex items-center space-x-3">
                  <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-slate-100 text-slate-600">
                    <Icon className="h-4 w-4" />
                  </div>
                  <div>
                    <p className="font-semibold text-slate-800">{item.label}</p>
                    <p className="text-[11px] text-slate-400">{item.desc}</p>
                  </div>
                </div>
                <span className="text-[11px] text-slate-400 font-medium">↵</span>
              </div>
            );
          })}
        </div>

        {query.trim() && (
          <div className="border-t border-slate-100 bg-slate-50/60 p-2.5 px-4 text-xs text-slate-600 flex items-center justify-between">
            <span>Press Enter to ask AWY: <strong>&ldquo;{query}&rdquo;</strong></span>
            <span className="rounded bg-blue-600 px-2 py-0.5 text-white font-semibold text-[10px]">
              Execute
            </span>
          </div>
        )}
      </div>
    </div>
  );
};
