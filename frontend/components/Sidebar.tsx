"use client";

import React from "react";
import {
  AwyLogo,
  HomeIcon,
  VoiceIcon,
  ChatIcon,
  AgentsIcon,
  MemoryIcon,
  TasksIcon,
  IntegrationsIcon,
  AnalyticsIcon,
  SettingsIcon,
  HelpIcon,
  CarIcon,
  CompareIcon,
  PersonIcon,
  DocumentIcon,
} from "./AwyIcons";

export type NavTab =
  | "home"
  | "vehicles"
  | "compare"
  | "voice"
  | "chat"
  | "crm"
  | "finance"
  | "agents"
  | "memory"
  | "tasks"
  | "integrations"
  | "analytics"
  | "settings"
  | "help";

interface SidebarProps {
  activeTab: NavTab;
  setActiveTab: (tab: NavTab) => void;
  mobileOpen?: boolean;
  onCloseMobile?: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  activeTab,
  setActiveTab,
  mobileOpen = false,
  onCloseMobile,
}) => {
  const mainNavItems = [
    { id: "home" as NavTab, label: "Home", icon: HomeIcon },
    { id: "vehicles" as NavTab, label: "Vehicles", icon: CarIcon },
    { id: "compare" as NavTab, label: "Compare", icon: CompareIcon },
    { id: "voice" as NavTab, label: "Voice", icon: VoiceIcon },
    { id: "chat" as NavTab, label: "Chat", icon: ChatIcon },
    { id: "crm" as NavTab, label: "CRM Leads", icon: PersonIcon },
    { id: "finance" as NavTab, label: "Finance & EMI", icon: DocumentIcon },
    { id: "agents" as NavTab, label: "Agents", icon: AgentsIcon },
    { id: "memory" as NavTab, label: "Memory", icon: MemoryIcon },
    { id: "tasks" as NavTab, label: "Tasks", icon: TasksIcon },
    { id: "integrations" as NavTab, label: "Integrations", icon: IntegrationsIcon },
    { id: "analytics" as NavTab, label: "Analytics", icon: AnalyticsIcon },
  ];

  const bottomNavItems = [
    { id: "settings" as NavTab, label: "Settings", icon: SettingsIcon },
    { id: "help" as NavTab, label: "Help", icon: HelpIcon },
  ];

  const handleSelect = (tab: NavTab) => {
    setActiveTab(tab);
    if (onCloseMobile) onCloseMobile();
  };

  return (
    <>
      {/* Mobile Backdrop */}
      {mobileOpen && (
        <div
          onClick={onCloseMobile}
          className="fixed inset-0 z-40 bg-slate-900/20 backdrop-blur-xs md:hidden"
        />
      )}

      {/* Main Sidebar */}
      <aside
        className={`fixed top-0 bottom-0 left-0 z-50 flex w-60 flex-col justify-between border-r border-slate-200/80 bg-white px-3 py-5 transition-transform duration-200 md:static md:translate-x-0 ${
          mobileOpen ? "translate-x-0 shadow-xl" : "-translate-x-full md:translate-x-0"
        }`}
      >
        <div className="flex flex-col space-y-7">
          {/* Brand Logo & Name */}
          <div
            onClick={() => handleSelect("home")}
            className="flex items-center space-x-3 px-3 cursor-pointer select-none group"
          >
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50/60 p-1.5 transition-transform group-hover:scale-105">
              <AwyLogo className="h-full w-full" />
            </div>
            <div>
              <span className="text-base font-bold tracking-tight text-slate-900">
                AWY
              </span>
              <p className="text-[11px] font-medium text-slate-400 -mt-0.5">
                Agent With You
              </p>
            </div>
          </div>

          {/* Navigation Links */}
          <nav className="flex flex-col space-y-1">
            {mainNavItems.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => handleSelect(item.id)}
                  className={`group flex items-center space-x-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all ${
                    isActive
                      ? "bg-blue-50/80 text-blue-600 font-semibold shadow-2xs"
                      : "text-slate-600 hover:bg-slate-50 hover:text-slate-900"
                  }`}
                >
                  <Icon
                    className={`h-5 w-5 transition-colors ${
                      isActive ? "text-blue-600" : "text-slate-400 group-hover:text-slate-600"
                    }`}
                  />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>
        </div>

        {/* Bottom Section */}
        <div className="border-t border-slate-100 pt-4 flex flex-col space-y-1">
          {bottomNavItems.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => handleSelect(item.id)}
                className={`group flex items-center space-x-3 rounded-xl px-3 py-2 text-sm font-medium transition-all ${
                  isActive
                    ? "bg-blue-50/80 text-blue-600 font-semibold shadow-2xs"
                    : "text-slate-500 hover:bg-slate-50 hover:text-slate-900"
                }`}
              >
                <Icon
                  className={`h-5 w-5 transition-colors ${
                    isActive ? "text-blue-600" : "text-slate-400 group-hover:text-slate-600"
                  }`}
                />
                <span>{item.label}</span>
              </button>
            );
          })}
        </div>
      </aside>
    </>
  );
};
