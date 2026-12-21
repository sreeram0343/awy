"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Sidebar, NavTab } from "../../components/Sidebar";
import { TopHeader } from "../../components/TopHeader";
import { AutomotiveAssistant, ConversationTurn } from "../../components/AutomotiveAssistant";
import { FinanceCalculator } from "../../components/FinanceCalculator";
import { CustomerTestDrivesView } from "../../components/CustomerTestDrivesView";
import { CustomerPrivacyView } from "../../components/CustomerPrivacyView";
import { MyVehiclesView } from "../../components/MyVehiclesView";
import { OwnershipSupportView } from "../../components/OwnershipSupportView";
import { CommandPalette } from "../../components/CommandPalette";
import { VoiceSettingsModal } from "../../components/VoiceSettingsModal";
import { HelpModal } from "../../components/HelpModal";
import { TabTransition } from "../../components/MotionPrimitives";

const VALID_TABS: NavTab[] = [
  "assistant",
  "finance",
  "test_drives",
  "my_vehicles",
  "ownership_support",
  "history",
  "settings",
];

function parseTabParam(raw: string | null): NavTab {
  if (raw && (VALID_TABS as string[]).includes(raw)) {
    return raw as NavTab;
  }
  return "assistant";
}

function AssistantWorkspace() {
  const searchParams = useSearchParams();
  const [activeTab, setActiveTab] = useState<NavTab>(() => parseTabParam(searchParams.get("tab")));
  const [language, setLanguage] = useState<"en" | "ml">("en");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const [conversation, setConversation] = useState<ConversationTurn[]>([]);
  const [sessionId, setSessionId] = useState<string>(
    () => `awy-conv-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
  );
  const [externalPrompt, setExternalPrompt] = useState<string | null>(null);

  const [commandPaletteOpen, setCommandPaletteOpen] = useState(false);
  const [voiceSettingsOpen, setVoiceSettingsOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      try {
        const previousSession = window.sessionStorage.getItem("awy_session");
        if (previousSession) setSessionId(previousSession);
        const rawHistory = window.localStorage.getItem("awy_customer_conversation");
        if (rawHistory) {
          const parsedHist = JSON.parse(rawHistory);
          if (Array.isArray(parsedHist)) {
            const seenIds = new Set<string>();
            const normalized = parsedHist.map((item: ConversationTurn, idx: number) => {
              const baseId = typeof item.id === "string" && item.id ? item.id : `restored-${idx}`;
              const uniqueId = seenIds.has(baseId) ? `${baseId}-${idx}` : baseId;
              seenIds.add(uniqueId);
              return { ...item, id: uniqueId };
            });
            setConversation(normalized);
          }
        }
      } catch {
        // Ignore corrupt local storage entries
      }
    }, 0);
    return () => window.clearTimeout(timer);
  }, []);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCommandPaletteOpen((prev) => !prev);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const handleSelectTab = useCallback((tab: NavTab) => {
    if (tab === "help") {
      setHelpOpen(true);
      return;
    }
    setActiveTab(tab);
  }, []);

  const handleAppendTurn = useCallback((turn: ConversationTurn) => {
    try {
      window.sessionStorage.setItem("awy_session", sessionId);
    } catch {
      // Keep in-memory turns available when storage is blocked.
    }
    setConversation((prev) => {
      const next = [...prev, turn];
      try {
        window.localStorage.setItem("awy_customer_conversation", JSON.stringify(next.slice(-60)));
      } catch {
        // Ignore storage quota issues
      }
      return next;
    });
  }, [sessionId]);

  const handleRateTurn = useCallback((turnId: string, rating: "positive" | "negative") => {
    setConversation((prev) => {
      const next = prev.map((t) => (t.id === turnId ? { ...t, feedbackRating: rating } : t));
      try {
        window.localStorage.setItem("awy_customer_conversation", JSON.stringify(next.slice(-60)));
      } catch {
        // Ignore storage errors
      }
      return next;
    });
  }, []);

  const handleClearConversation = useCallback(() => {
    setConversation([]);
    setSessionId(`awy-conv-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`);
    try {
      window.localStorage.removeItem("awy_customer_conversation");
      window.sessionStorage.removeItem("awy_session");
    } catch {
      // Ignore storage errors
    }
  }, []);

  const handleAskAI = useCallback((prompt: string) => {
    setExternalPrompt(prompt);
    setActiveTab("assistant");
  }, []);

  return (
    <div className="flex h-dvh overflow-hidden bg-slate-50 text-slate-900">
      <Sidebar
        activeTab={activeTab}
        setActiveTab={handleSelectTab}
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <TopHeader
          onOpenMobileMenu={() => setMobileMenuOpen(true)}
          onOpenCommandPalette={() => setCommandPaletteOpen(true)}
          language={language}
          setLanguage={setLanguage}
        />

        <main className={activeTab === "assistant" ? "min-h-0 flex-1 overflow-hidden" : "flex-1 overflow-y-auto px-4 py-6 sm:px-8"}>
          <div className="mx-auto h-full max-w-6xl">
            <TabTransition tabKey={activeTab} className={activeTab === "assistant" ? "h-full" : ""}>
              {activeTab === "assistant" && (
                <AutomotiveAssistant
                  sessionId={sessionId}
                  language={language}
                  setLanguage={setLanguage}
                  conversation={conversation}
                  onAppendTurn={handleAppendTurn}
                  onRateTurn={handleRateTurn}
                  onClearConversation={handleClearConversation}
                  externalPrompt={externalPrompt}
                  onClearExternalPrompt={() => setExternalPrompt(null)}
                  onOpenVoiceSettings={() => setVoiceSettingsOpen(true)}
                  onSwitchTab={handleSelectTab}
                />
              )}

              {activeTab === "finance" && (
                <FinanceCalculator language={language} />
              )}

              {activeTab === "test_drives" && (
                <CustomerTestDrivesView language={language} />
              )}

              {activeTab === "my_vehicles" && (
                <MyVehiclesView
                  language={language}
                  onAskAI={handleAskAI}
                  onOpenOwnershipSupport={() => setActiveTab("ownership_support")}
                />
              )}

              {activeTab === "ownership_support" && <OwnershipSupportView />}

              {activeTab === "history" && (
                <div className="space-y-6 pb-8">
                  <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-4">
                    <div>
                      <h2 className="text-xl font-semibold text-slate-900">Conversation History</h2>
                      <p className="text-sm text-slate-500">
                        Your automotive discovery turns from this browser session.
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => setActiveTab("assistant")}
                        className="rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-medium text-white transition-smooth hover:bg-slate-800"
                      >
                        Continue in Assistant
                      </button>
                      {conversation.length > 0 && (
                        <button
                          type="button"
                          onClick={handleClearConversation}
                          className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-rose-700 transition-smooth hover:bg-rose-50"
                        >
                          Clear History
                        </button>
                      )}
                    </div>
                  </div>

                  {conversation.length === 0 ? (
                    <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-10 text-center">
                      <p className="text-sm font-medium text-slate-700">
                        No saved automotive conversations yet.
                      </p>
                      <p className="mt-1 text-xs text-slate-500">
                        Start asking AWY in the AI Assistant tab to see your session transcript here.
                      </p>
                    </div>
                  ) : (
                    <div className="space-y-3">
                      {conversation.map((turn) => (
                        <div
                          key={turn.id}
                          className="rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs animate-awy-enter"
                        >
                          <div className="mb-1.5 flex items-center justify-between gap-2 text-[11px] text-slate-500">
                            <span className="font-semibold uppercase tracking-wider text-slate-700">
                              {turn.sender === "user" ? "You" : "AWY Assistant"}
                            </span>
                            <span>{turn.timestamp}</span>
                            <span>{Number.isNaN(Date.parse(turn.timestamp)) ? turn.timestamp : new Date(turn.timestamp).toLocaleString()}</span>
                          </div>
                          <p className="whitespace-pre-line text-sm text-slate-800">{turn.text}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {activeTab === "settings" && (
                <CustomerPrivacyView onOpenVoiceSettings={() => setVoiceSettingsOpen(true)} />
              )}
            </TabTransition>
          </div>
        </main>
      </div>

      <VoiceSettingsModal
        isOpen={voiceSettingsOpen}
        onClose={() => setVoiceSettingsOpen(false)}
        language={language}
        setLanguage={setLanguage}
      />

      <CommandPalette
        isOpen={commandPaletteOpen}
        onClose={() => setCommandPaletteOpen(false)}
        onSelectPrompt={handleAskAI}
        onNavigate={handleSelectTab}
      />

      <HelpModal isOpen={helpOpen} onClose={() => setHelpOpen(false)} />
    </div>
  );
}

export default function AssistantPage() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500">
          Loading AWY Automotive Workspace...
        </div>
      }
    >
      <AssistantWorkspace />
    </Suspense>
  );
}
