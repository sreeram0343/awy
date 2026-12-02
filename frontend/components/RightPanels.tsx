"use client";

import React, { useState } from "react";
import {
  PersonIcon,
  SearchIcon,
  CodeIcon,
  BookIcon,
  GoogleLogo,
  GmailLogo,
  GoogleCalendarLogo,
  GitHubLogo,
  NotionLogo,
  GoogleDriveLogo,
  SlackLogo,
  ChatIcon,
} from "./AwyIcons";

interface RightPanelsProps {
  onSelectAgent: (agentId: string) => void;
  onOpenAgentsTab: () => void;
  onOpenIntegrationsTab: () => void;
  onSelectConversation: (title: string) => void;
}

export const RightPanels: React.FC<RightPanelsProps> = ({
  onSelectAgent,
  onOpenAgentsTab,
  onOpenIntegrationsTab,
  onSelectConversation,
}) => {
  const [selectedAgentId, setSelectedAgentId] = useState<string>("personal");

  // Agent data matching screenshot
  const agents = [
    {
      id: "personal",
      name: "Personal Assistant",
      desc: "Daily tasks, schedule, email",
      status: "Active",
      color: "purple",
      icon: PersonIcon,
      bg: "bg-purple-100/70 text-purple-600",
    },
    {
      id: "research",
      name: "Research Agent",
      desc: "Web search, analysis, reports",
      status: "Active",
      color: "blue",
      icon: SearchIcon,
      bg: "bg-blue-100/70 text-blue-600",
    },
    {
      id: "dev",
      name: "Dev Assistant",
      desc: "Code, GitHub, documentation",
      status: "Idle",
      color: "emerald",
      icon: CodeIcon,
      bg: "bg-emerald-100/70 text-emerald-600",
    },
    {
      id: "learning",
      name: "Learning Agent",
      desc: "Self-improvement, memory",
      status: "Active",
      color: "amber",
      icon: BookIcon,
      bg: "bg-amber-100/70 text-amber-600",
    },
  ];

  // Integrations matching screenshot
  const [integrations, setIntegrations] = useState([
    { id: "google", name: "Google", icon: GoogleLogo, connected: true },
    { id: "gmail", name: "Gmail", icon: GmailLogo, connected: true },
    { id: "calendar", name: "Calendar", icon: GoogleCalendarLogo, connected: true },
    { id: "github", name: "GitHub", icon: GitHubLogo, connected: true },
    { id: "notion", name: "Notion", icon: NotionLogo, connected: true },
    { id: "drive", name: "Drive", icon: GoogleDriveLogo, connected: true },
    { id: "slack", name: "Slack", icon: SlackLogo, connected: true },
  ]);

  const [syncFeedback, setSyncFeedback] = useState<string | null>(null);

  const handleTileClick = (name: string) => {
    setSyncFeedback(`Synced with ${name}`);
    setTimeout(() => setSyncFeedback(null), 2000);
  };

  // Recent conversations matching screenshot
  const recentConversations = [
    { id: "rc1", title: "Plan my college project", time: "2 min ago" },
    { id: "rc2", title: "Summarize this research paper", time: "18 min ago" },
    { id: "rc3", title: "What's on my schedule tomorrow?", time: "1 hour ago" },
    { id: "rc4", title: "Show me GitHub issues", time: "3 hours ago" },
    { id: "rc5", title: "Ideas for final year presentation", time: "5 hours ago" },
  ];

  return (
    <div className="flex flex-col space-y-4">
      {/* 1. Your Agents Card */}
      <div className="rounded-3xl border border-slate-200/80 bg-white p-5 shadow-xs">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <h3 className="text-sm font-semibold text-slate-900">Your Agents</h3>
          <button
            onClick={onOpenAgentsTab}
            className="text-xs font-medium text-blue-600 hover:text-blue-700 hover:underline"
          >
            See all
          </button>
        </div>

        <div className="mt-3 flex flex-col space-y-2">
          {agents.map((agent) => {
            const Icon = agent.icon;
            const isSelected = selectedAgentId === agent.id;
            return (
              <div
                key={agent.id}
                onClick={() => {
                  setSelectedAgentId(agent.id);
                  onSelectAgent(agent.id);
                }}
                className={`flex items-center justify-between rounded-2xl p-2.5 cursor-pointer transition ${
                  isSelected
                    ? "bg-blue-50/70 border border-blue-200/60"
                    : "hover:bg-slate-50 border border-transparent"
                }`}
              >
                <div className="flex items-center space-x-3">
                  <div className={`flex h-9 w-9 items-center justify-center rounded-xl ${agent.bg}`}>
                    <Icon className="h-5 w-5" />
                  </div>
                  <div>
                    <h4 className="text-xs font-bold text-slate-900 leading-tight">
                      {agent.name}
                    </h4>
                    <p className="text-[11px] text-slate-400 font-normal">
                      {agent.desc}
                    </p>
                  </div>
                </div>

                {/* Status Dot Pill */}
                <div className="flex items-center space-x-1.5 text-[11px] font-medium text-slate-600">
                  <span
                    className={`h-2 w-2 rounded-full ${
                      agent.status === "Active" ? "bg-emerald-500" : "bg-slate-300"
                    }`}
                  />
                  <span>{agent.status}</span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* 2. Integrations Card */}
      <div className="rounded-3xl border border-slate-200/80 bg-white p-5 shadow-xs">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <h3 className="text-sm font-semibold text-slate-900">Integrations</h3>
          <button
            onClick={onOpenIntegrationsTab}
            className="text-xs font-medium text-blue-600 hover:text-blue-700 hover:underline"
          >
            Manage
          </button>
        </div>

        {syncFeedback && (
          <div className="mt-2 text-center text-[11px] font-medium text-emerald-600 bg-emerald-50 py-1 rounded-lg">
            ✓ {syncFeedback}
          </div>
        )}

        {/* 4x2 Grid of Icon Squares */}
        <div className="mt-3.5 grid grid-cols-4 gap-2.5">
          {integrations.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                onClick={() => handleTileClick(item.name)}
                title={`Sync with ${item.name}`}
                className="group flex h-13 flex-col items-center justify-center rounded-2xl border border-slate-200/90 bg-white shadow-2xs hover:border-blue-300 hover:bg-blue-50/30 hover:scale-105 active:scale-95 transition-all"
              >
                <Icon className="h-6 w-6" />
              </button>
            );
          })}

          {/* Add Integration (+) button */}
          <button
            onClick={onOpenIntegrationsTab}
            title="Connect new service"
            className="flex h-13 items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-slate-50/50 text-slate-400 hover:border-blue-400 hover:text-blue-600 hover:bg-blue-50/20 transition-all"
          >
            <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M12 4v16m8-8H4" />
            </svg>
          </button>
        </div>
      </div>

      {/* 3. Recent Conversations Card */}
      <div className="rounded-3xl border border-slate-200/80 bg-white p-5 shadow-xs">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <h3 className="text-sm font-semibold text-slate-900">Recent Conversations</h3>
          <button
            onClick={() => onSelectConversation("Recent conversations")}
            className="text-xs font-medium text-blue-600 hover:text-blue-700 hover:underline"
          >
            View all
          </button>
        </div>

        <div className="mt-3 flex flex-col space-y-2">
          {recentConversations.map((item) => (
            <div
              key={item.id}
              onClick={() => onSelectConversation(item.title)}
              className="group flex items-center justify-between rounded-xl p-2 hover:bg-slate-50 cursor-pointer transition select-none"
            >
              <div className="flex items-center space-x-2.5 overflow-hidden">
                <ChatIcon className="h-4 w-4 shrink-0 text-slate-400 group-hover:text-blue-600 transition-colors" />
                <span className="truncate text-xs font-medium text-slate-700 group-hover:text-slate-900">
                  {item.title}
                </span>
              </div>
              <span className="shrink-0 text-[10px] text-slate-400 ml-2">
                {item.time}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
