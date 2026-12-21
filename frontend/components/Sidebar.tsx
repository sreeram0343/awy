"use client";

import React from "react";
import Link from "next/link";
import {
  AwyLogo,
  VoiceIcon,
  DocumentIcon,
  ClockIcon,
  HeartIcon,
  SettingsIcon,
  HelpIcon,
  CheckIcon,
  ShieldIcon,
} from "./AwyIcons";

export type NavTab =
  | "assistant"
  | "finance"
  | "test_drives"
  | "my_vehicles"
  | "ownership_support"
  | "history"
  | "settings"
  | "help";

interface SidebarProps {
  activeTab: NavTab;
  setActiveTab: (tab: NavTab) => void;
  ownedCount?: number;
  mobileOpen?: boolean;
  onCloseMobile?: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  activeTab,
  setActiveTab,
  ownedCount = 0,
  mobileOpen = false,
  onCloseMobile,
}) => {
  const mainNavItems = [
    { id: "assistant" as NavTab, label: "Voice assistant", icon: VoiceIcon },
    { id: "finance" as NavTab, label: "Finance & EMI", icon: DocumentIcon },
    { id: "test_drives" as NavTab, label: "Test Drives", icon: CheckIcon },
    { id: "my_vehicles" as NavTab, label: "My Vehicles", icon: HeartIcon, badge: ownedCount || undefined },
    { id: "ownership_support" as NavTab, label: "Ownership Support", icon: ShieldIcon },
    { id: "history" as NavTab, label: "History", icon: ClockIcon },
  ];

  const bottomNavItems = [
    { id: "settings" as NavTab, label: "Profile & settings", icon: SettingsIcon },
    { id: "help" as NavTab, label: "Help", icon: HelpIcon },
  ];

  const handleSelect = (tab: NavTab) => {
    setActiveTab(tab);
    if (onCloseMobile) onCloseMobile();
  };

  return (
    <>
      {mobileOpen && (
        <div
          onClick={onCloseMobile}
          className="fixed inset-0 z-40 bg-slate-900/20 backdrop-blur-xs md:hidden animate-awy-fade"
        />
      )}

      <aside
        className={`fixed top-0 bottom-0 left-0 z-50 flex w-60 overflow-y-auto flex-col justify-between border-r border-slate-200/80 bg-white px-3.5 py-5 transition-transform duration-200 md:static md:translate-x-0 ${
          mobileOpen ? "translate-x-0 shadow-xl" : "-translate-x-full md:translate-x-0"
        }`}
      >
        <div className="flex flex-col space-y-6">
          <Link
            href="/"
            className="flex items-center space-x-3 px-2.5 select-none group"
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-xl text-black p-0.5">
              <AwyLogo className="h-full w-full" />
            </div>
            <div>
              <span className="text-base font-bold tracking-tight text-slate-900">AWY</span>
              <p className="text-[11px] font-medium text-slate-500 -mt-0.5">
                Agent with you
              </p>
            </div>
          </Link>

          <nav className="flex flex-col space-y-1" aria-label="Customer Navigation">
            {mainNavItems.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  aria-current={activeTab === item.id ? "page" : undefined}
                  onClick={() => handleSelect(item.id)}
                  className={`group flex items-center justify-between rounded-xl px-3 py-2.5 text-sm font-medium transition-smooth active:scale-[0.99] ${
                    isActive
                      ? "bg-indigo-50 text-indigo-700 font-semibold shadow-2xs"
                      : "text-slate-600 hover:bg-slate-50 hover:text-slate-900"
                  }`}
                >
                  <span className="flex items-center space-x-3">
                    <Icon
                      className={`h-4 w-4 transition-transform duration-150 group-hover:scale-105 ${
                        isActive ? "text-indigo-600" : "text-slate-400 group-hover:text-slate-600"
                      }`}
                    />
                    <span>{item.label}</span>
                  </span>
                  {item.badge !== undefined && (
                    <span className="rounded-full bg-indigo-100 px-2 py-0.5 text-[11px] font-semibold text-indigo-700">
                      {item.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        <div className="border-t border-slate-100 pt-4 flex flex-col space-y-1">
          {bottomNavItems.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                aria-current={activeTab === item.id ? "page" : undefined}
                  onClick={() => handleSelect(item.id)}
                className={`group flex items-center space-x-3 rounded-xl px-3 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-indigo-50 text-indigo-700 font-semibold"
                    : "text-slate-500 hover:bg-slate-50 hover:text-slate-900"
                }`}
              >
                <Icon
                  className={`h-4 w-4 ${
                    isActive ? "text-indigo-600" : "text-slate-400 group-hover:text-slate-600"
                  }`}
                />
                <span>{item.label}</span>
              </button>
            );
          })}
          <Link
            href="/login"
            className="mt-2 rounded-xl border border-indigo-200 bg-indigo-50/50 px-3 py-2 text-center text-xs font-semibold text-indigo-700 hover:bg-indigo-100/70 transition-smooth"
          >
            Customer Google Sign In
          </Link>
          <Link
            href="/staff"
            className="mt-1.5 rounded-xl border border-slate-200 px-3 py-2 text-center text-xs font-semibold text-slate-600 hover:border-indigo-300 hover:text-indigo-700 transition-smooth"
          >
            Dealership Staff Sign In
          </Link>
        </div>
      </aside>
    </>
  );
};
