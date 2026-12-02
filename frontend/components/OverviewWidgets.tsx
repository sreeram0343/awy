"use client";

import React, { useState } from "react";
import {
  CheckIcon,
  MailIcon,
  DocumentIcon,
  ClockIcon,
  BrainIcon,
} from "./AwyIcons";

interface OverviewWidgetsProps {
  onOpenTasks: () => void;
  onOpenMemory: () => void;
  onOpenAnalytics: () => void;
}

export const OverviewWidgets: React.FC<OverviewWidgetsProps> = ({
  onOpenTasks,
  onOpenMemory,
  onOpenAnalytics,
}) => {
  const [timeframe, setTimeframe] = useState<"This Week" | "Last Week" | "This Month">("This Week");
  const [showTimeframeDropdown, setShowTimeframeDropdown] = useState(false);
  const [hoveredBarIndex, setHoveredBarIndex] = useState<number | null>(null);

  // Bar chart data matching screenshot profile
  const usageData = [
    { day: "Mon", height: 50, hours: "3.2h", queries: 28 },
    { day: "Tue", height: 42, hours: "2.8h", queries: 24 },
    { day: "Wed", height: 68, hours: "4.5h", queries: 39 },
    { day: "Thu", height: 45, hours: "3.0h", queries: 26 },
    { day: "Fri", height: 62, hours: "4.1h", queries: 35 },
    { day: "Sat", height: 75, hours: "5.2h", queries: 48 },
    { day: "Sun", height: 92, hours: "6.4h", queries: 54 },
  ];

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      {/* 1. Today's Overview Card */}
      <div className="flex flex-col justify-between rounded-3xl border border-slate-200/80 bg-white p-5 shadow-xs">
        <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
          <h3 className="text-sm font-semibold text-slate-900">Today&apos;s Overview</h3>
          <button
            onClick={onOpenTasks}
            className="text-xs font-medium text-blue-600 hover:text-blue-700 hover:underline"
          >
            View details
          </button>
        </div>

        {/* 4 Stat Badges matching reference screenshot */}
        <div className="mt-3 grid grid-cols-4 gap-2 text-center">
          {/* Tasks Completed */}
          <div
            onClick={onOpenTasks}
            className="flex flex-col items-center justify-center rounded-2xl bg-slate-50/70 p-2.5 hover:bg-blue-50/50 cursor-pointer transition"
          >
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-blue-100/70 text-blue-600">
              <CheckIcon className="h-4 w-4" />
            </div>
            <span className="mt-1.5 text-lg font-bold text-slate-900 leading-none">3</span>
            <span className="mt-1 text-[10px] text-slate-500 font-normal leading-tight">
              Tasks completed
            </span>
          </div>

          {/* Emails Handled */}
          <div className="flex flex-col items-center justify-center rounded-2xl bg-slate-50/70 p-2.5 hover:bg-purple-50/50 cursor-pointer transition">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-purple-100/70 text-purple-600">
              <MailIcon className="h-4 w-4" />
            </div>
            <span className="mt-1.5 text-lg font-bold text-slate-900 leading-none">2</span>
            <span className="mt-1 text-[10px] text-slate-500 font-normal leading-tight">
              Emails handled
            </span>
          </div>

          {/* Research Report */}
          <div className="flex flex-col items-center justify-center rounded-2xl bg-slate-50/70 p-2.5 hover:bg-emerald-50/50 cursor-pointer transition">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-100/70 text-emerald-600">
              <DocumentIcon className="h-4 w-4" />
            </div>
            <span className="mt-1.5 text-lg font-bold text-slate-900 leading-none">1</span>
            <span className="mt-1 text-[10px] text-slate-500 font-normal leading-tight">
              Research report
            </span>
          </div>

          {/* Time Saved */}
          <div className="flex flex-col items-center justify-center rounded-2xl bg-slate-50/70 p-2.5 hover:bg-amber-50/50 cursor-pointer transition">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-amber-100/70 text-amber-600">
              <ClockIcon className="h-4 w-4" />
            </div>
            <span className="mt-1.5 text-lg font-bold text-slate-900 leading-none">45m</span>
            <span className="mt-1 text-[10px] text-slate-500 font-normal leading-tight">
              Time saved
            </span>
          </div>
        </div>
      </div>

      {/* 2. Memory Insights Card */}
      <div className="flex flex-col justify-between rounded-3xl border border-slate-200/80 bg-white p-5 shadow-xs">
        <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
          <h3 className="text-sm font-semibold text-slate-900">Memory Insights</h3>
          <button
            onClick={onOpenMemory}
            className="text-xs font-medium text-blue-600 hover:text-blue-700 hover:underline"
          >
            View all
          </button>
        </div>

        <div className="mt-3 flex items-start space-x-3">
          {/* Purple Brain Icon Box */}
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-purple-100/70 text-purple-600">
            <BrainIcon className="h-5 w-5" />
          </div>

          <div className="flex-1">
            <h4 className="text-xs font-bold text-slate-800 leading-tight">
              AWY has learned 5 new things about you
            </h4>

            {/* Bullet points matching screenshot */}
            <ul className="mt-2 space-y-1 text-[11px] text-slate-600">
              <li className="flex items-center space-x-1.5">
                <span className="h-1.5 w-1.5 rounded-2xs bg-blue-500" />
                <span>You prefer concise summaries</span>
              </li>
              <li className="flex items-center space-x-1.5">
                <span className="h-1.5 w-1.5 rounded-2xs bg-blue-500" />
                <span>You&apos;re working on a final year project</span>
              </li>
              <li className="flex items-center space-x-1.5">
                <span className="h-1.5 w-1.5 rounded-2xs bg-blue-500" />
                <span>You&apos;re interested in AI and automation</span>
              </li>
            </ul>
          </div>
        </div>
      </div>

      {/* 3. Usage Card with Bar Chart */}
      <div className="flex flex-col justify-between rounded-3xl border border-slate-200/80 bg-white p-5 shadow-xs">
        <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
          <h3 className="text-sm font-semibold text-slate-900">Usage</h3>

          {/* Timeframe Dropdown */}
          <div className="relative">
            <button
              onClick={() => setShowTimeframeDropdown(!showTimeframeDropdown)}
              className="flex items-center space-x-1 rounded-md border border-slate-200 bg-white px-2 py-0.5 text-xs font-medium text-slate-600 hover:border-slate-300 transition"
            >
              <span>{timeframe}</span>
              <svg className="h-3 w-3 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
              </svg>
            </button>

            {showTimeframeDropdown && (
              <div className="absolute right-0 mt-1 w-32 rounded-xl border border-slate-200 bg-white p-1 shadow-lg z-50 text-xs">
                {(["This Week", "Last Week", "This Month"] as const).map((t) => (
                  <button
                    key={t}
                    onClick={() => {
                      setTimeframe(t);
                      setShowTimeframeDropdown(false);
                    }}
                    className={`w-full text-left rounded-md px-2.5 py-1 transition ${
                      timeframe === t ? "bg-blue-50 text-blue-600 font-semibold" : "text-slate-600 hover:bg-slate-50"
                    }`}
                  >
                    {t}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* 7 Vertical Purple Bars Chart matching screenshot */}
        <div className="mt-3">
          <div className="flex h-20 items-end justify-between px-1">
            {usageData.map((item, idx) => (
              <div
                key={item.day}
                onMouseEnter={() => setHoveredBarIndex(idx)}
                onMouseLeave={() => setHoveredBarIndex(null)}
                className="group relative flex flex-col items-center flex-1 cursor-pointer"
              >
                {/* Hover Tooltip */}
                {hoveredBarIndex === idx && (
                  <div className="absolute -top-8 z-20 whitespace-nowrap rounded-md bg-slate-900 px-2 py-0.5 text-[10px] font-semibold text-white shadow-md">
                    {item.hours} ({item.queries} runs)
                  </div>
                )}

                {/* Vertical Bar */}
                <div className="w-full flex items-end justify-center h-full">
                  <div
                    style={{ height: `${item.height}%` }}
                    className="w-3 rounded-t-sm bg-indigo-300 transition-all duration-300 group-hover:bg-indigo-500"
                  />
                </div>

                {/* Day Label */}
                <span className="mt-1.5 text-[10px] text-slate-400 font-medium">
                  {item.day}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
