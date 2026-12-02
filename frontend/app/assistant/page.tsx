"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { API_V1_BASE } from "../../lib/api";
import { Sidebar, NavTab } from "../../components/Sidebar";
import { TopHeader } from "../../components/TopHeader";
import { AutomotiveAssistant, ConversationTurn } from "../../components/AutomotiveAssistant";
import { VehicleCatalogView } from "../../components/VehicleCatalogView";
import { VehicleComparisonView } from "../../components/VehicleComparisonView";
import { FinanceCalculator } from "../../components/FinanceCalculator";
import { CustomerTestDrivesView } from "../../components/CustomerTestDrivesView";
import { CustomerPrivacyView } from "../../components/CustomerPrivacyView";
import { Vehicle, VehicleCard } from "../../components/VehicleCard";
import { VehicleDetailsModal } from "../../components/VehicleDetailsModal";
import { TestDriveModal } from "../../components/TestDriveModal";
import { CommandPalette } from "../../components/CommandPalette";
import { VoiceSettingsModal } from "../../components/VoiceSettingsModal";
import { HelpModal } from "../../components/HelpModal";

const VALID_TABS: NavTab[] = [
  "assistant",
  "vehicles",
  "compare",
  "finance",
  "test_drives",
  "saved",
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

  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [catalogError, setCatalogError] = useState<string | null>(null);
  const [savedIds, setSavedIds] = useState<string[]>([]);
  const [comparingVehicles, setComparingVehicles] = useState<Vehicle[]>([]);
  const [conversation, setConversation] = useState<ConversationTurn[]>([]);
  const [externalPrompt, setExternalPrompt] = useState<string | null>(null);

  const [detailsVehicle, setDetailsVehicle] = useState<Vehicle | null>(null);
  const [financeVehicle, setFinanceVehicle] = useState<Vehicle | null>(null);
  const [testDriveVehicle, setTestDriveVehicle] = useState<Vehicle | null>(null);

  const [commandPaletteOpen, setCommandPaletteOpen] = useState(false);
  const [voiceSettingsOpen, setVoiceSettingsOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);

  useEffect(() => {
    let active = true;
    const loadVehicles = async () => {
      try {
        const res = await fetch(`${API_V1_BASE}/vehicles`);
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        const json = await res.json();
        if (active) {
          setVehicles(Array.isArray(json.data) ? json.data : []);
          setCatalogError(null);
        }
      } catch {
        if (active) {
          setCatalogError("Unable to reach the vehicle catalog service right now.");
        }
      }
    };
    loadVehicles();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      try {
        const rawSaved = window.localStorage.getItem("awy_saved_vehicles");
        if (rawSaved) {
          const parsed = JSON.parse(rawSaved);
          if (Array.isArray(parsed)) setSavedIds(parsed);
        }
        const rawHistory = window.localStorage.getItem("awy_customer_conversation");
        if (rawHistory) {
          const parsedHist = JSON.parse(rawHistory);
          if (Array.isArray(parsedHist)) setConversation(parsedHist);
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

  const handleToggleFavourite = useCallback((vehicle: Vehicle) => {
    setSavedIds((prev) => {
      const next = prev.includes(vehicle.id)
        ? prev.filter((id) => id !== vehicle.id)
        : [...prev, vehicle.id];
      try {
        window.localStorage.setItem("awy_saved_vehicles", JSON.stringify(next));
      } catch {
        // Ignore storage quota issues
      }
      return next;
    });
  }, []);

  const handleToggleCompare = useCallback((vehicle: Vehicle) => {
    setComparingVehicles((prev) => {
      if (prev.some((v) => v.id === vehicle.id)) {
        return prev.filter((v) => v.id !== vehicle.id);
      }
      if (prev.length >= 3) {
        return [...prev.slice(1), vehicle];
      }
      return [...prev, vehicle];
    });
  }, []);

  const handleAppendTurn = useCallback((turn: ConversationTurn) => {
    setConversation((prev) => {
      const next = [...prev, turn];
      try {
        window.localStorage.setItem("awy_customer_conversation", JSON.stringify(next.slice(-60)));
      } catch {
        // Ignore storage quota issues
      }
      return next;
    });
  }, []);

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
    try {
      window.localStorage.removeItem("awy_customer_conversation");
    } catch {
      // Ignore storage errors
    }
  }, []);

  const handleAskAI = useCallback((prompt: string) => {
    setExternalPrompt(prompt);
    setActiveTab("assistant");
  }, []);

  const savedVehiclesList = vehicles.filter((v) => savedIds.includes(v.id));

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50 text-slate-900">
      <Sidebar
        activeTab={activeTab}
        setActiveTab={handleSelectTab}
        savedCount={savedIds.length}
        compareCount={comparingVehicles.length}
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

        {catalogError && (
          <div className="border-b border-amber-200 bg-amber-50 px-6 py-2 text-xs text-amber-800">
            {catalogError}
          </div>
        )}

        <main className="flex-1 overflow-y-auto px-4 py-6 sm:px-8">
          <div className="mx-auto max-w-6xl">
            {activeTab === "assistant" && (
              <AutomotiveAssistant
                language={language}
                setLanguage={setLanguage}
                conversation={conversation}
                onAppendTurn={handleAppendTurn}
                onRateTurn={handleRateTurn}
                onClearConversation={handleClearConversation}
                externalPrompt={externalPrompt}
                onClearExternalPrompt={() => setExternalPrompt(null)}
                onSelectVehicleForDetails={(v) => setDetailsVehicle(v)}
                onSelectVehicleForEMI={(v) => {
                  setFinanceVehicle(v);
                  setActiveTab("finance");
                }}
                onSelectVehicleForTestDrive={(v) => setTestDriveVehicle(v)}
                onToggleCompare={handleToggleCompare}
                onOpenCompare={() => setActiveTab("compare")}
                comparingVehicles={comparingVehicles}
                favourites={savedIds}
                onToggleFavourite={handleToggleFavourite}
                onOpenVoiceSettings={() => setVoiceSettingsOpen(true)}
              />
            )}

            {activeTab === "vehicles" && (
              <VehicleCatalogView
                language={language}
                onSelectVehicleForDetails={(v) => setDetailsVehicle(v)}
                onSelectVehicleForEMI={(v) => {
                  setFinanceVehicle(v);
                  setActiveTab("finance");
                }}
                onSelectVehicleForTestDrive={(v) => setTestDriveVehicle(v)}
                onOpenCompareView={() => setActiveTab("compare")}
                comparingVehicles={comparingVehicles}
                onToggleCompare={handleToggleCompare}
                favourites={savedIds}
                onToggleFavourite={handleToggleFavourite}
              />
            )}

            {activeTab === "compare" && (
              <VehicleComparisonView
                vehicles={comparingVehicles}
                allVehicles={vehicles}
                onRemoveVehicle={(id) =>
                  setComparingVehicles((prev) => prev.filter((v) => v.id !== id))
                }
                onAddVehicle={handleToggleCompare}
                language={language}
                onOpenTestDrive={(v) => setTestDriveVehicle(v)}
                onOpenEMI={(v) => {
                  setFinanceVehicle(v);
                  setActiveTab("finance");
                }}
                onAskAI={handleAskAI}
                onOpenDetails={(v) => setDetailsVehicle(v)}
              />
            )}

            {activeTab === "finance" && (
              <FinanceCalculator selectedVehicle={financeVehicle} language={language} />
            )}

            {activeTab === "test_drives" && (
              <CustomerTestDrivesView vehicles={vehicles} language={language} />
            )}

            {activeTab === "saved" && (
              <div className="space-y-6 pb-8">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-4">
                  <div>
                    <h2 className="text-xl font-semibold text-slate-900">Saved Vehicles</h2>
                    <p className="text-sm text-slate-500">
                      Shortlisted cars and motorcycles saved in your browser for quick comparison.
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setActiveTab("vehicles")}
                    className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    Browse Catalog
                  </button>
                </div>

                {savedVehiclesList.length === 0 ? (
                  <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-10 text-center">
                    <p className="text-sm font-medium text-slate-700">No vehicles saved yet.</p>
                    <p className="mt-1 text-xs text-slate-500">
                      Save any car or motorcycle from Explore Vehicles or AI Assistant results.
                    </p>
                    <button
                      type="button"
                      onClick={() => setActiveTab("vehicles")}
                      className="mt-4 rounded-xl bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-800"
                    >
                      Explore Vehicles
                    </button>
                  </div>
                ) : (
                  <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
                    {savedVehiclesList.map((v) => (
                      <div key={v.id} className="space-y-2">
                        <VehicleCard
                          vehicle={v}
                          language={language}
                          isComparing={comparingVehicles.some((c) => c.id === v.id)}
                          onToggleCompare={handleToggleCompare}
                          onAction={(action, veh) => {
                            if (action === "details") setDetailsVehicle(veh);
                            if (action === "test_drive") setTestDriveVehicle(veh);
                            if (action === "finance") {
                              setFinanceVehicle(veh);
                              setActiveTab("finance");
                            }
                          }}
                        />
                        <button
                          type="button"
                          onClick={() => handleToggleFavourite(v)}
                          className="w-full rounded-xl border border-slate-200 bg-white py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50"
                        >
                          Remove from Saved
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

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
                      className="rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-medium text-white hover:bg-slate-800"
                    >
                      Continue in Assistant
                    </button>
                    {conversation.length > 0 && (
                      <button
                        type="button"
                        onClick={handleClearConversation}
                        className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-rose-700 hover:bg-rose-50"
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
                        className="rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs"
                      >
                        <div className="mb-1.5 flex items-center justify-between gap-2 text-[11px] text-slate-500">
                          <span className="font-semibold uppercase tracking-wider text-slate-700">
                            {turn.sender === "user" ? "You" : "AWY Assistant"}
                          </span>
                          <span>{new Date(turn.timestamp).toLocaleString()}</span>
                        </div>
                        <p className="whitespace-pre-line text-sm text-slate-800">{turn.text}</p>
                        {turn.vehicles && turn.vehicles.length > 0 && (
                          <p className="mt-2 text-xs text-slate-500">
                            Referenced vehicles:{" "}
                            {turn.vehicles.map((v) => `${v.make} ${v.model}`).join(", ")}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {activeTab === "settings" && (
              <CustomerPrivacyView onOpenVoiceSettings={() => setVoiceSettingsOpen(true)} />
            )}
          </div>
        </main>
      </div>

      <VehicleDetailsModal
        vehicle={detailsVehicle}
        isOpen={Boolean(detailsVehicle)}
        onClose={() => setDetailsVehicle(null)}
        language={language}
        isFavourite={detailsVehicle ? savedIds.includes(detailsVehicle.id) : false}
        onToggleFavourite={handleToggleFavourite}
        onAddToCompare={handleToggleCompare}
        onOpenTestDrive={(v) => {
          setDetailsVehicle(null);
          setTestDriveVehicle(v);
        }}
        onOpenEMI={(v) => {
          setDetailsVehicle(null);
          setFinanceVehicle(v);
          setActiveTab("finance");
        }}
        onAskAI={(prompt) => {
          setDetailsVehicle(null);
          handleAskAI(prompt);
        }}
      />

      <TestDriveModal
        vehicle={testDriveVehicle}
        isOpen={Boolean(testDriveVehicle)}
        onClose={() => setTestDriveVehicle(null)}
        language={language}
      />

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
