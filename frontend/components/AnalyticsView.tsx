"use client";

import React, { useCallback, useEffect, useState } from "react";
import { API_V1_BASE } from "../lib/api";

interface AnalyticsViewProps {
  token: string;
  canRun: boolean;
  language: "en" | "ml";
}

interface EvalSummary {
  measured: boolean;
  total_agent_runs: number;
  average_latency_ms: number | null;
  tool_success_rate_percent: number | null;
  feedback_count: number;
  csat_percent: number | null;
  latest_benchmark: {
    suite_name: string;
    prompt_version: string;
    passed_cases: number;
    total_cases: number;
    metrics: { pass_rate_percent?: number; avg_latency_ms?: number };
    created_at: string;
  } | null;
}

export const AnalyticsView: React.FC<AnalyticsViewProps> = ({ language, token, canRun }) => {
  const [summary, setSummary] = useState<EvalSummary | null>(null);
  const [httpStats, setHttpStats] = useState<{ request_count?: number; error_count?: number; average_latency_ms?: number } | null>(null);
  const [runningEval, setRunningEval] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadTelemetry = useCallback(async () => {
    setErrorMsg(null);
    try {
      const [evRes, metRes] = await Promise.all([
        fetch(`${API_V1_BASE}/operations/evaluation`, { headers: { Authorization: `Bearer ${token}` } }),
        fetch(`${API_V1_BASE}/metrics`),
      ]);
      if (evRes.ok) {
        const j = await evRes.json();
        setSummary(j.data);
      }
      if (metRes.ok) {
        const m = await metRes.json();
        setHttpStats(m.data);
      }
    } catch {
      setErrorMsg("Backend telemetry endpoints are currently unreachable.");
    }
  }, [token]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadTelemetry();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadTelemetry]);

  const handleRunEvaluation = async () => {
    setRunningEval(true);
    setErrorMsg(null);
    try {
      const res = await fetch(`${API_V1_BASE}/operations/evaluate`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
        body: JSON.stringify({ prompt_version: "v1.0", config_version: "v1.0" }),
      });
      if (!res.ok) {
        setErrorMsg(`Evaluation run failed (${res.status}).`);
      } else {
        await loadTelemetry();
      }
    } catch {
      setErrorMsg("Unable to execute evaluation suite against backend.");
    } finally {
      setRunningEval(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between border-b border-slate-200/80 pb-5 gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900 sm:text-2xl">
            {language === "ml" ? "അനലിറ്റിക്സ് & പെർഫോമൻസ്" : "Measured Agent Telemetry & Evaluations"}
          </h1>
          <p className="mt-1 text-xs text-slate-500">
            Live metrics derived strictly from persisted agent runs, tool records, and evaluation suites.
          </p>
        </div>

        <button
          onClick={handleRunEvaluation}
          disabled={!canRun || runningEval}
          className="rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-blue-700 disabled:opacity-50"
        >
          {runningEval ? "Running LangGraph Eval..." : "Run Evaluation Suite"}
        </button>
      </div>

      {errorMsg && (
        <div className="mt-4 rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-800">
          {errorMsg}
        </div>
      )}

      <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs">
          <span className="text-xs font-medium text-slate-500">Persisted Agent Runs</span>
          <div className="mt-2 text-2xl font-bold text-slate-900">
            {summary ? summary.total_agent_runs : "—"}
          </div>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs">
          <span className="text-xs font-medium text-slate-500">Avg Agent Latency</span>
          <div className="mt-2 text-2xl font-bold text-slate-900">
            {summary?.average_latency_ms != null ? `${summary.average_latency_ms} ms` : "Unmeasured"}
          </div>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs">
          <span className="text-xs font-medium text-slate-500">Tool Success Rate</span>
          <div className="mt-2 text-2xl font-bold text-slate-900">
            {summary?.tool_success_rate_percent != null ? `${summary.tool_success_rate_percent}%` : "Unmeasured"}
          </div>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs">
          <span className="text-xs font-medium text-slate-500">Measured CSAT</span>
          <div className="mt-2 text-2xl font-bold text-slate-900">
            {summary?.csat_percent != null ? `${summary.csat_percent}%` : "No feedback yet"}
          </div>
        </div>
      </div>

      <div className="mt-6 grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div className="rounded-3xl border border-slate-200/80 bg-white p-5 shadow-xs">
          <h4 className="text-xs font-bold text-slate-800">Latest Benchmark Run</h4>
          {summary?.latest_benchmark ? (
            <div className="mt-3 space-y-2 text-xs text-slate-600">
              <div className="flex justify-between py-1 border-b border-slate-100">
                <span>Suite</span>
                <span className="font-semibold text-slate-900">{summary.latest_benchmark.suite_name}</span>
              </div>
              <div className="flex justify-between py-1 border-b border-slate-100">
                <span>Passed Cases</span>
                <span className="font-semibold text-emerald-700">
                  {summary.latest_benchmark.passed_cases} / {summary.latest_benchmark.total_cases}
                </span>
              </div>
              <div className="flex justify-between py-1">
                <span>Prompt Version</span>
                <span className="font-semibold text-slate-900">{summary.latest_benchmark.prompt_version}</span>
              </div>
            </div>
          ) : (
            <p className="mt-3 text-xs text-slate-400">No persisted evaluation runs recorded yet.</p>
          )}
        </div>

        <div className="rounded-3xl border border-slate-200/80 bg-white p-5 shadow-xs">
          <h4 className="text-xs font-bold text-slate-800">HTTP Gateway Metrics</h4>
          <div className="mt-3 space-y-2 text-xs text-slate-600">
            <div className="flex justify-between py-1 border-b border-slate-100">
              <span>Total Requests</span>
              <span className="font-semibold text-slate-900">{httpStats?.request_count ?? "—"}</span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-100">
              <span>5xx Errors</span>
              <span className="font-semibold text-slate-900">{httpStats?.error_count ?? "—"}</span>
            </div>
            <div className="flex justify-between py-1">
              <span>Mean Request Latency</span>
              <span className="font-semibold text-slate-900">
                {httpStats?.average_latency_ms != null ? `${httpStats.average_latency_ms} ms` : "—"}
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
