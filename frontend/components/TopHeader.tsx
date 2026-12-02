"use client";

import React, { useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { SearchIcon } from "./AwyIcons";

interface TopHeaderProps {
  onOpenMobileMenu?: () => void;
  onOpenCommandPalette: () => void;
  language: "en" | "ml";
  setLanguage: (lang: "en" | "ml") => void;
  onSelectPrompt?: (prompt: string) => void;
}

export const TopHeader: React.FC<TopHeaderProps> = ({
  onOpenMobileMenu,
  onOpenCommandPalette,
  language,
  setLanguage,
  onSelectPrompt,
}) => {
  const [showNotifications, setShowNotifications] = useState(false);
  const [showProfileMenu, setShowProfileMenu] = useState(false);
  const [hasUnread, setHasUnread] = useState(true);

  const notifications = [
    {
      id: "n1",
      title: "Calendar Event Tomorrow",
      desc: "AI Project Standup at 10:00 AM & Research Review at 2:30 PM",
      time: "10 min ago",
      type: "calendar",
    },
    {
      id: "n2",
      title: "Research Agent Completed",
      desc: "Synthesized 6 academic benchmark publications on multimodal models",
      time: "45 min ago",
      type: "agent",
    },
    {
      id: "n3",
      title: "GitHub Sync Active",
      desc: "3 open issues synced from sreeram0343/Evo-Adapt",
      time: "2 hours ago",
      type: "github",
    },
  ];

  return (
    <header className="sticky top-0 z-30 flex h-16 w-full items-center justify-between border-b border-slate-200/80 bg-white/95 px-4 backdrop-blur-xs sm:px-6 lg:px-8">
      {/* Left: Mobile hamburger + Search Box */}
      <div className="flex flex-1 items-center space-x-3">
        {/* Mobile menu button */}
        <button
          onClick={onOpenMobileMenu}
          className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 text-slate-600 md:hidden hover:bg-slate-50"
          aria-label="Toggle navigation"
        >
          <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6h16M4 12h16M4 18h16" />
          </svg>
        </button>

        {/* Precision Search bar matching reference screenshot */}
        <div
          onClick={onOpenCommandPalette}
          className="group flex w-full max-w-md items-center justify-between rounded-xl border border-slate-200/90 bg-slate-50/60 px-3.5 py-2 text-sm text-slate-500 shadow-2xs transition-all hover:border-slate-300 hover:bg-white cursor-pointer select-none"
        >
          <div className="flex items-center space-x-2.5">
            <SearchIcon className="h-4 w-4 text-slate-400 group-hover:text-slate-600 transition-colors" />
            <span className="text-slate-500 text-xs sm:text-sm font-normal">
              Ask AWY anything...
            </span>
          </div>

          {/* Keyboard shortcut pill: ⌘ K */}
          <div className="flex items-center space-x-1 rounded-md border border-slate-200 bg-white px-1.5 py-0.5 text-[11px] font-semibold text-slate-500 shadow-2xs">
            <span>⌘</span>
            <span>K</span>
          </div>
        </div>
      </div>

      {/* Right Controls: Staff Portal, Notifications & User Profile */}
      <div className="flex items-center space-x-3 sm:space-x-4">
        <Link
          href="/staff"
          className="hidden sm:inline-flex items-center rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:border-blue-300 hover:text-blue-600 transition"
        >
          Staff CRM
        </Link>
        {/* Notification Bell */}
        <div className="relative">
          <button
            onClick={() => {
              setShowNotifications(!showNotifications);
              setShowProfileMenu(false);
              setHasUnread(false);
            }}
            className="relative flex h-9 w-9 items-center justify-center rounded-lg text-slate-600 hover:bg-slate-50 transition"
            aria-label="View notifications"
          >
            <svg
              className="h-5 w-5"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth={1.8}
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9"
              />
            </svg>
            {hasUnread && (
              <span className="absolute top-2 right-2 h-2 w-2 rounded-full bg-red-500 ring-2 ring-white" />
            )}
          </button>

          {/* Notifications Dropdown */}
          {showNotifications && (
            <div className="absolute right-0 mt-2 w-80 rounded-2xl border border-slate-200 bg-white p-3 shadow-xl z-50">
              <div className="flex items-center justify-between border-b border-slate-100 pb-2 px-1">
                <span className="text-xs font-semibold text-slate-900">Notifications</span>
                <span className="text-[11px] text-blue-600 font-medium cursor-pointer hover:underline">
                  Mark all as read
                </span>
              </div>
              <div className="mt-2 flex flex-col space-y-2">
                {notifications.map((item) => (
                  <div
                    key={item.id}
                    onClick={() => {
                      if (onSelectPrompt) {
                        onSelectPrompt(
                          item.type === "calendar"
                            ? "Can you check my schedule for tomorrow and prepare a summary?"
                            : item.type === "github"
                            ? "Show me GitHub issues"
                            : "Summarize this research paper"
                        );
                      }
                      setShowNotifications(false);
                    }}
                    className="flex flex-col space-y-0.5 rounded-xl p-2 hover:bg-slate-50 cursor-pointer transition"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-slate-800">{item.title}</span>
                      <span className="text-[10px] text-slate-400">{item.time}</span>
                    </div>
                    <p className="text-[11px] text-slate-500 leading-tight">{item.desc}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* User Profile matching reference screenshot */}
        <div className="relative">
          <div
            onClick={() => {
              setShowProfileMenu(!showProfileMenu);
              setShowNotifications(false);
            }}
            className="flex items-center space-x-2.5 rounded-xl p-1.5 hover:bg-slate-50 cursor-pointer select-none transition"
          >
            {/* Rohan Avatar Photo */}
            <div className="relative h-8 w-8 overflow-hidden rounded-full ring-1 ring-slate-200">
              <Image
                src="/rohan.jpg"
                alt="Rohan"
                width={32}
                height={32}
                className="h-full w-full object-cover"
                priority
              />
            </div>

            {/* User Name & Plan */}
            <div className="hidden sm:flex flex-col text-left leading-tight">
              <span className="text-xs font-semibold text-slate-800">Rohan</span>
              <span className="text-[11px] text-slate-400">Free Plan</span>
            </div>

            {/* Dropdown Chevron */}
            <svg
              className="h-3.5 w-3.5 text-slate-400"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth={2}
            >
              <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
            </svg>
          </div>

          {/* Profile Dropdown */}
          {showProfileMenu && (
            <div className="absolute right-0 mt-2 w-64 rounded-2xl border border-slate-200 bg-white p-3 shadow-xl z-50">
              <div className="flex items-center space-x-3 border-b border-slate-100 pb-3 px-1">
                <div className="relative h-10 w-10 overflow-hidden rounded-full ring-1 ring-slate-200">
                  <Image
                    src="/rohan.jpg"
                    alt="Rohan"
                    width={40}
                    height={40}
                    className="h-full w-full object-cover"
                  />
                </div>
                <div>
                  <p className="text-sm font-semibold text-slate-900">Rohan Nambiar</p>
                  <p className="text-xs text-slate-400">rohan@example.com</p>
                </div>
              </div>

              <div className="mt-2 space-y-1 text-xs">
                {/* Language Switcher */}
                <div className="flex items-center justify-between rounded-lg px-2.5 py-2 hover:bg-slate-50">
                  <span className="text-slate-600 font-medium">Language</span>
                  <div className="flex items-center space-x-1 bg-slate-100 p-0.5 rounded-md">
                    <button
                      onClick={() => setLanguage("en")}
                      className={`px-2 py-0.5 rounded text-[11px] font-semibold transition ${
                        language === "en" ? "bg-white text-blue-600 shadow-2xs" : "text-slate-500"
                      }`}
                    >
                      EN
                    </button>
                    <button
                      onClick={() => setLanguage("ml")}
                      className={`px-2 py-0.5 rounded text-[11px] font-semibold transition ${
                        language === "ml" ? "bg-white text-blue-600 shadow-2xs" : "text-slate-500"
                      }`}
                    >
                      മലയാളം
                    </button>
                  </div>
                </div>

                <div className="flex items-center justify-between rounded-lg px-2.5 py-2 hover:bg-slate-50">
                  <span className="text-slate-600 font-medium">Subscription</span>
                  <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[11px] font-semibold text-blue-700">
                    Free Tier
                  </span>
                </div>

                <div className="flex items-center justify-between rounded-lg px-2.5 py-2 hover:bg-slate-50 cursor-pointer">
                  <span className="text-slate-600 font-medium">Persistent Memory</span>
                  <span className="text-[11px] text-emerald-600 font-semibold">Active (Qdrant)</span>
                </div>

                <div className="border-t border-slate-100 pt-1">
                  <button
                    onClick={() => setShowProfileMenu(false)}
                    className="w-full text-left rounded-lg px-2.5 py-2 text-xs font-medium text-red-600 hover:bg-red-50 transition"
                  >
                    Sign Out
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
};
