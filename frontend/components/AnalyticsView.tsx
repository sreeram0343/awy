"use client";

import React, { useState } from "react";
import { AnalyticsIcon, ClockIcon, CheckIcon } from "./AwyIcons";

interface AnalyticsViewProps {
  language: "en" | "ml";
}

export const AnalyticsView: React.FC<AnalyticsViewProps> = ({ language }) => {
  const [timeframe, setTimeframe] = useState<"7D" | "30D" | "90D">("7D");

  const metrics = [
    { label: "Total Queries Run", value: "248", change: "+18%", icon: AnalyticsIcon, color: "blue" },
    { label: "Total Time Saved", value: "14.8 hrs", change: "+24%", icon: ClockIcon, color: "purple" },
    { label: "Avg Execution Latency", value: "22.4 ms", change: "-12%", icon: AnalyticsIcon, color: "emerald" },
    { label: "Agent CSAT Score", value: "4.92 / 5", change: "+0.3", icon: CheckIcon, color: "amber" },
  ];

  const agentDistribution = [
    { name: "Personal Assistant (Scheduling & Email)", percentage: 38, count: "94 runs", color: "bg-purple-500" },
    { name: "Research Agent (Multimodal & Literature)", percentage: 32, count: "79 runs", color: "bg-blue-500" },
    { name: "Dev Assistant (GitHub & Code)", percentage: 18, count: "45 runs", color: "bg-emerald-500" },
    { name: "Learning Agent (Memory & Optimization)", percentage: 12, count: "30 runs", color: "bg-amber-500" },
  ];

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between border-b border-slate-200/80 pb-5 gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900 sm:text-2xl">
            {language === "ml" ? "അനലിറ്റിക്സ് & പെർഫോമൻസ്" : "Agent Telemetry & Analytics"}
          </h1>
          <p className="mt-1 text-xs text-slate-500">
            Real-time tracking of speech recognition, intent execution latency, and token efficiency.
          </p>
        </div>

        <div className="flex items-center space-x-1 rounded-xl border border-slate-200 bg-white p-1">
          {(["7D", "30D", "90D"] as const).map((t) => (
            <button
              key={t}
              onClick={() => setTimeframe(t)}
              className={`rounded-lg px-3 py-1 text-xs font-semibold transition ${
                timeframe === t ? "bg-blue-600 text-white shadow-2xs" : "text-slate-600 hover:bg-slate-50"
              }`}
            >
              {t}
            </button>
          ))}
        </div>
      </div>

      {/* 4 Stat Badges */}
      <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-4">
        {metrics.map((m, i) => (
          <div key={i} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs">
            <span className="text-xs font-medium text-slate-500">{m.label}</span>
            <div className="mt-2 flex items-baseline justify-between">
              <span className="text-2xl font-bold text-slate-900">{m.value}</span>
              <span className="text-xs font-semibold text-emerald-600">{m.change}</span>
            </div>
          </div>
        ))}
      </div>

      {/* Agent Workload Distribution */}
      <div className="mt-6 rounded-3xl border border-slate-200/80 bg-white p-6 shadow-xs">
        <h3 className="text-sm font-bold text-slate-900">Workload Distribution by Specialist Agent</h3>
        <p className="mt-0.5 text-xs text-slate-400">Proportion of queries routed through supervisor hierarchy</p>

        <div className="mt-4 space-y-3">
          {agentDistribution.map((item, idx) => (
            <div key={idx} className="space-y-1">
              <div className="flex justify-between text-xs font-medium text-slate-700">
                <span>{item.name}</span>
                <span className="text-slate-500">{item.count} ({item.percentage}%)</span>
              </div>
              <div className="h-2 w-full rounded-full bg-slate-100 overflow-hidden">
                <div
                  style={{ width: `${item.percentage}%` }}
                  className={`h-full rounded-full ${item.color}`}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Latency & Verification Benchmark */}
      <div className="mt-6 grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div className="rounded-3xl border border-slate-200/80 bg-white p-5 shadow-xs">
          <h4 className="text-xs font-bold text-slate-800">Voice Latency Benchmarks</h4>
          <div className="mt-3 space-y-2 text-xs text-slate-600">
            <div className="flex justify-between py-1 border-b border-slate-100">
              <span>Speech-to-Text Recognition</span>
              <span className="font-semibold text-slate-900">&lt; 40 ms</span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-100">
              <span>Agent Intent Routing (Supervisor)</span>
              <span className="font-semibold text-slate-900">18.2 ms</span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-100">
              <span>Interruption / Barge-in Cutoff</span>
              <span className="font-semibold text-emerald-600">&lt; 90 ms</span>
            </div>
            <div className="flex justify-between py-1">
              <span>Audio Synthesis Output</span>
              <span className="font-semibold text-slate-900">32.0 ms</span>
            </div>
          </div>
        </div>

        <div className="rounded-3xl border border-slate-200/80 bg-white p-5 shadow-xs">
          <h4 className="text-xs font-bold text-slate-800">Safety & Compliance Guardrails</h4>
          <div className="mt-3 space-y-2 text-xs text-slate-600">
            <div className="flex items-center space-x-2 py-1 border-b border-slate-100">
              <span className="text-emerald-500 font-bold">✓</span>
              <span>Zero-Hallucination Fact Checking Active</span>
            </div>
            <div className="flex items-center space-x-2 py-1 border-b border-slate-100">
              <span className="text-emerald-500 font-bold">✓</span>
              <span>DPDP Consent & Zero Client PII Exposure</span>
            </div>
            <div className="flex items-center space-x-2 py-1 border-b border-slate-100">
              <span className="text-emerald-500 font-bold">✓</span>
              <span>Bilingual Code-Switching Naturalizer</span>
            </div>
            <div className="flex items-center space-x-2 py-1">
              <span className="text-emerald-500 font-bold">✓</span>
              <span>Persistent Qdrant Vector Checkpoint Wall</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
