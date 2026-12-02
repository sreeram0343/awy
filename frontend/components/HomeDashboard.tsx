"use client";

import React, { useState } from "react";
import { CentralVoiceWorkspace, TranscriptItem } from "./CentralVoiceWorkspace";
import { LiveTranscript } from "./LiveTranscript";
import { OverviewWidgets } from "./OverviewWidgets";
import { RightPanels } from "./RightPanels";
import { NavTab } from "./Sidebar";

import Image from "next/image";
import { Vehicle } from "./VehicleCard";
import { API_V1_BASE } from "../lib/api";

interface HomeDashboardProps {
  language: "en" | "ml";
  setActiveTab: (tab: NavTab) => void;
  onOpenVoiceSettings: () => void;
  externalPrompt?: string | null;
  onClearExternalPrompt?: () => void;
  onSelectVehicleForDetails?: (vehicle: Vehicle) => void;
  onOpenTestDrive?: (vehicle: Vehicle) => void;
  onOpenEMI?: (vehicle: Vehicle) => void;
}

export const HomeDashboard: React.FC<HomeDashboardProps> = ({
  language,
  setActiveTab,
  onOpenVoiceSettings,
  externalPrompt,
  onClearExternalPrompt,
  onSelectVehicleForDetails,
  onOpenTestDrive,
  onOpenEMI,
}) => {
  // Initial messages matching the exact reference screenshot
  const [messages, setMessages] = useState<TranscriptItem[]>([
    {
      id: "msg-1",
      sender: "user",
      text: "Can you check my schedule for tomorrow and prepare a summary?",
      timestamp: "10:24 AM",
    },
    {
      id: "msg-2",
      sender: "agent",
      text: "Sure! I'll check your calendar and prepare a summary for tomorrow.",
      timestamp: "10:24 AM",
      toolTrace: {
        tool_name: "google_calendar_sync",
        status: "success",
        output_summary: "Retrieved 3 scheduled events from connected Google Calendar",
        latency_ms: 18.2,
      },
    },
  ]);

  const [activeAgentName, setActiveAgentName] = useState("Personal Assistant");
  const [recommendedVehicles, setRecommendedVehicles] = useState<Vehicle[]>([]);
  const reactId = React.useId();
  const sessionId = "awy-session-" + reactId.replace(/[^a-zA-Z0-9_-]/g, "");

  const handleNewMessage = (msg: TranscriptItem) => {
    setMessages((prev) => [...prev, msg]);
  };

  const handleClearTranscript = () => {
    setMessages([]);
  };

  const handleSendMessage = React.useCallback(async (text: string) => {
    const userMsg: TranscriptItem = {
      id: `u-${Date.now()}`,
      sender: "user",
      text: text,
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    };
    setMessages((prev) => [...prev, userMsg]);

    try {
      const res = await fetch(`${API_V1_BASE}/voice/text`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          session_id: sessionId,
          text: text,
          language: language,
        }),
      });
      const json = await res.json();
      setRecommendedVehicles(json.data?.recommended_vehicles || []);
      const agentMsg: TranscriptItem = {
        id: `a-${Date.now()}`,
        sender: "agent",
        text: json.data?.response_text || "I have completed your request.",
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        toolTrace: json.data?.tool_executed,
      };
      setMessages((prev) => [...prev, agentMsg]);
    } catch {
      const agentMsg: TranscriptItem = {
        id: `a-${Date.now()}`,
        sender: "agent",
        text: "Unable to reach the AWY backend service right now. Please verify the API server is running.",
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      };
      setMessages((prev) => [...prev, agentMsg]);
    }
  }, [language, sessionId]);

  // Handle external prompt execution (from Search bar or Recent conversations)
  React.useEffect(() => {
    if (!externalPrompt) return;
    const timer = window.setTimeout(() => {
      handleSendMessage(externalPrompt);
      if (onClearExternalPrompt) onClearExternalPrompt();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [externalPrompt, handleSendMessage, onClearExternalPrompt]);

  const handleSelectRecentConversation = (title: string) => {
    handleSendMessage(title);
  };

  const handleSelectAgent = (agentId: string) => {
    const map: Record<string, string> = {
      personal: "Personal Assistant",
      research: "Research Agent",
      dev: "Dev Assistant",
      learning: "Learning Agent",
    };
    setActiveAgentName(map[agentId] || "Supervisor Agent");
  };

  return (
    <div className="flex-1 p-4 sm:p-6 lg:p-8">
      {/* Precision 2-Column Dashboard Grid matching screenshot */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        {/* Left / Center Main Column (approx 68% width: 8 of 12 cols on desktop) */}
        <div className="flex flex-col space-y-5 xl:col-span-8">
          {/* Card 1: Central Voice-Agent Workspace */}
          <CentralVoiceWorkspace
            language={language}
            onNewMessage={handleNewMessage}
            onOpenSettings={onOpenVoiceSettings}
            activeAgentName={activeAgentName}
            sessionId={sessionId}
            onVehicleCardsUpdated={setRecommendedVehicles}
          />

          {/* Card 2: Live Transcript */}
          <LiveTranscript
            messages={messages}
            onClear={handleClearTranscript}
            onSendMessage={handleSendMessage}
            language={language}
          />

          {/* Recommended Vehicles Card if any recommended */}
          {recommendedVehicles.length > 0 && (
            <div className="rounded-3xl border border-blue-200/80 bg-blue-50/30 p-5 shadow-xs space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center space-x-2">
                  <span className="flex h-2 w-2 rounded-full bg-blue-600 animate-pulse" />
                  <h4 className="text-xs font-bold uppercase tracking-wider text-blue-900">
                    AWY Recommended Vehicles
                  </h4>
                </div>
                <button
                  onClick={() => setActiveTab("vehicles")}
                  className="text-xs font-semibold text-blue-600 hover:underline"
                >
                  View Full Catalog →
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                {recommendedVehicles.map((v) => (
                  <div key={v.id} className="flex items-center justify-between rounded-2xl border border-slate-200/90 bg-white p-3.5 shadow-2xs hover:border-blue-400 transition">
                    <div className="flex items-center space-x-3">
                      <div className="relative h-14 w-20 overflow-hidden rounded-xl bg-slate-100 shrink-0">
                        <Image src={v.image_url || "/vehicles/tata_nexon.jpg"} alt={v.model} fill className="object-cover" />
                      </div>
                      <div>
                        <span className="text-[10px] font-bold text-blue-600 uppercase">{v.make}</span>
                        <h5 className="text-xs font-bold text-slate-900">{v.model}</h5>
                        <p className="text-[11px] font-mono font-semibold text-slate-800">
                          ₹{(v.ex_showroom_price / 100000).toFixed(2)} Lakh
                        </p>
                      </div>
                    </div>
                    <div className="flex flex-col space-y-1">
                      <button
                        onClick={() => onSelectVehicleForDetails && onSelectVehicleForDetails(v)}
                        className="rounded-lg bg-blue-600 px-3 py-1 text-[11px] font-semibold text-white shadow-2xs hover:bg-blue-700"
                      >
                        Specs
                      </button>
                      <button
                        onClick={() => onOpenTestDrive && onOpenTestDrive(v)}
                        className="rounded-lg border border-slate-200 px-3 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-50"
                      >
                        Test Drive
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Row 3: Today's Overview, Memory Insights, and Usage Widgets */}
          <OverviewWidgets
            onOpenTasks={() => setActiveTab("tasks")}
            onOpenMemory={() => setActiveTab("memory")}
            onOpenAnalytics={() => setActiveTab("analytics")}
          />
        </div>

        {/* Right-Side Panels Column (approx 32% width: 4 of 12 cols on desktop) */}
        <div className="xl:col-span-4">
          <RightPanels
            onSelectAgent={handleSelectAgent}
            onOpenAgentsTab={() => setActiveTab("agents")}
            onOpenIntegrationsTab={() => setActiveTab("integrations")}
            onSelectConversation={handleSelectRecentConversation}
          />
        </div>
      </div>
    </div>
  );
};
