"use client";

import React from "react";
import type { WebSearchSource } from "./AutomotiveAssistant";
import { CarIcon, CheckIcon, DocumentIcon } from "./AwyIcons";

export interface DiscoveryRequirements {
  body_type?: string;
  max_price?: number;
  fuel_type?: string;
  transmission?: string;
  usage?: string;
  payment?: string;
  down_payment?: number;
  monthly_limit?: number;
  tenure_months?: number;
  rate?: number;
  family_use?: boolean;
  daily_km?: number;
}

export interface ExecutedToolSummary {
  tool_name: string;
  status: string;
  output_summary?: string;
  latency_ms?: number;
}

interface LiveRecommendationPanelProps {
  language: "en" | "ml";
  requirements: DiscoveryRequirements;
  intent?: string | null;
  activeAgent?: string | null;
  lastTool?: ExecutedToolSummary | null;
  webSearchSources: WebSearchSource[];
  webSearchError?: string | null;
  onQuickPrompt: (prompt: string) => void;
  onSwitchWorkspaceTab?: (tab: "finance" | "test_drives" | "ownership_support") => void;
}

function formatInr(amount: number): string {
  if (amount >= 100000) {
    return `₹${(amount / 100000).toFixed(2).replace(/\.00$/, "")} Lakh`;
  }
  return `₹${amount.toLocaleString("en-IN")}`;
}

export const LiveRecommendationPanel: React.FC<LiveRecommendationPanelProps> = ({
  language,
  requirements,
  intent,
  activeAgent,
  lastTool,
  webSearchSources,
  webSearchError,
  onQuickPrompt,
  onSwitchWorkspaceTab,
}) => {
  const criteria: { label: string; value: string }[] = [];
  if (requirements.body_type) criteria.push({ label: "Body Type", value: requirements.body_type });
  if (requirements.max_price) criteria.push({ label: "On-Road Budget", value: formatInr(requirements.max_price) });
  if (requirements.fuel_type) criteria.push({ label: "Fuel", value: requirements.fuel_type });
  if (requirements.transmission) criteria.push({ label: "Transmission", value: requirements.transmission });
  if (requirements.usage) criteria.push({ label: "Primary Use", value: requirements.usage });
  if (requirements.payment) {
    criteria.push({
      label: "Payment",
      value: requirements.payment === "full" ? "Pay in Full" : "Monthly EMI",
    });
  }
  if (requirements.down_payment !== undefined) {
    criteria.push({ label: "Down Payment", value: formatInr(requirements.down_payment) });
  }
  if (requirements.monthly_limit) {
    criteria.push({ label: "EMI Comfort", value: `${formatInr(requirements.monthly_limit)}/mo` });
  }
  if (requirements.tenure_months) {
    criteria.push({ label: "Tenure", value: `${requirements.tenure_months} mos` });
  }

  const totalPlanningSlots = 6;
  const filledCoreSlots = [
    requirements.body_type,
    requirements.max_price,
    requirements.fuel_type,
    requirements.transmission,
    requirements.usage,
    requirements.payment,
  ].filter(Boolean).length;
  const progressPercent = Math.round((filledCoreSlots / totalPlanningSlots) * 100);

  const suggestions: { title: string; subtitle: string; prompt?: string; tab?: "finance" | "test_drives" | "ownership_support" }[] = [];

  if (!requirements.max_price) {
    suggestions.push({
      title: language === "ml" ? "ബജറ്റ് പങ്കിടൂ" : "Set your on-road budget",
      subtitle: "e.g., Under ₹15 lakh with 5-year EMI",
      prompt: "My on-road budget is 15 lakh",
    });
  } else {
    suggestions.push({
      title: language === "ml" ? "കൃത്യമായ EMI കണക്കാക്കൂ" : "Run full EMI & RTO breakdown",
      subtitle: `Deterministic Kerala/state calculation for ${formatInr(requirements.max_price)}`,
      tab: "finance",
    });
  }

  if (filledCoreSlots >= 3) {
    suggestions.push({
      title: language === "ml" ? "ടെസ്റ്റ് ഡ്രൈവ് ബുക്ക് ചെയ്യൂ" : "Coordinate a consented test drive",
      subtitle: "Check real dealership slot availability",
      tab: "test_drives",
    });
  }

  suggestions.push({
    title: language === "ml" ? "സുരക്ഷയും മൈലേജും പരിശോധിക്കൂ" : "Check safety & mileage facts",
    subtitle: "Sourced automotive verification via AWY",
    prompt: "What are key safety and mileage factors for family cars in this budget?",
  });

  return (
    <aside
      aria-label="Live Recommendations and Discovery Profile"
      className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs animate-awy-enter"
    >
      <div className="flex items-center justify-between border-b border-slate-100 pb-3">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-wider text-indigo-700">
            Live Recommendation Engine
          </p>
          <h2 className="text-sm font-bold text-slate-900">
            {language === "ml" ? "തത്സമയ നിർദ്ദേശങ്ങൾ" : "Live Insights & Next Steps"}
          </h2>
        </div>
        {intent && (
          <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[10px] font-semibold text-indigo-700 ring-1 ring-indigo-200">
            {intent.replace(/_/g, " ")}
          </span>
        )}
      </div>

      {/* Discovery Progress */}
      <div className="space-y-2">
        <div className="flex items-center justify-between text-[11px] text-slate-500">
          <span>Discovery Profile</span>
          <span className="font-semibold text-slate-700">{progressPercent}%</span>
        </div>
        <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
          <div
            className="h-full rounded-full bg-indigo-600 transition-all duration-300"
            style={{ width: `${progressPercent}%` }}
          />
        </div>

        {criteria.length === 0 ? (
          <p className="pt-1 text-xs text-slate-500">
            Share your vehicle type, budget, or fuel preference to build live recommendations.
          </p>
        ) : (
          <div className="flex flex-wrap gap-1.5 pt-1">
            {criteria.map((c) => (
              <span
                key={c.label}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] animate-awy-fade"
              >
                <span className="text-slate-500">{c.label}:</span>
                <span className="font-semibold text-slate-800">{c.value}</span>
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Grounded Tool / Agent Telemetry */}
      {(activeAgent || lastTool) && (
        <div className="rounded-xl border border-slate-200 bg-slate-50/80 p-3 text-[11px] animate-awy-fade">
          <div className="flex items-center justify-between text-slate-600">
            <span className="font-semibold text-slate-800">
              Agent: {(activeAgent || "supervisor").replace(/_/g, " ")}
            </span>
            {lastTool && (
              <span className="inline-flex items-center gap-1 rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-800">
                <CheckIcon className="h-2.5 w-2.5" />
                {lastTool.tool_name}
              </span>
            )}
          </div>
          {lastTool?.output_summary && (
            <p className="mt-1 text-slate-600">{lastTool.output_summary}</p>
          )}
        </div>
      )}

      {/* Grounded Web Search Recommendation Cards */}
      {webSearchError && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-2.5 text-[11px] text-amber-800">
          Web search notice: {webSearchError}
        </div>
      )}

      {webSearchSources.length > 0 && (
        <div className="space-y-2">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            Live Web Recommendations ({webSearchSources.length})
          </p>
          <div className="space-y-2">
            {webSearchSources.slice(0, 4).map((src, idx) => (
              <a
                key={`${src.url}-${idx}`}
                href={src.url}
                target="_blank"
                rel="noopener noreferrer"
                className="block rounded-xl border border-slate-200 bg-slate-50/60 p-2.5 transition-smooth hover:border-indigo-300 hover:bg-indigo-50/40 animate-awy-enter"
                style={{ animationDelay: `${idx * 45}ms` }}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate text-xs font-semibold text-indigo-700">
                    [{idx + 1}] {src.title}
                  </span>
                  <span className="shrink-0 rounded bg-white px-1.5 py-0.5 text-[10px] font-medium text-slate-500 ring-1 ring-slate-200">
                    {src.source_name}
                  </span>
                </div>
                <p className="mt-1 line-clamp-2 text-[11px] text-slate-600">{src.snippet}</p>
              </a>
            ))}
          </div>
        </div>
      )}

      {/* Contextual Recommended Actions */}
      <div className="space-y-2 border-t border-slate-100 pt-3">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
          Recommended Actions
        </p>
        <div className="space-y-2">
          {suggestions.map((item) => (
            <button
              key={item.title}
              type="button"
              onClick={() => {
                if (item.tab && onSwitchWorkspaceTab) {
                  onSwitchWorkspaceTab(item.tab);
                } else if (item.prompt) {
                  onQuickPrompt(item.prompt);
                }
              }}
              className="flex w-full items-start gap-2.5 rounded-xl border border-slate-200 bg-white p-2.5 text-left transition-smooth hover:border-indigo-300 hover:bg-indigo-50/40"
            >
              <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
                {item.tab === "finance" ? (
                  <DocumentIcon className="h-3.5 w-3.5" />
                ) : (
                  <CarIcon className="h-3.5 w-3.5" />
                )}
              </span>
              <span className="min-w-0 flex-1">
                <span className="block text-xs font-semibold text-slate-800">{item.title}</span>
                <span className="block text-[11px] text-slate-500">{item.subtitle}</span>
              </span>
            </button>
          ))}
        </div>
      </div>
    </aside>
  );
};
