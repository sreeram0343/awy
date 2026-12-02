"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { API_V1_BASE } from "../lib/api";
import { AwyLogoMark, ShieldIcon } from "./AwyIcons";
import { Vehicle } from "./VehicleCard";
import { VehicleAdminModal } from "./VehicleAdminModal";
import { AnalyticsView } from "./AnalyticsView";

type StaffTab =
  | "overview"
  | "leads"
  | "inventory"
  | "appointments"
  | "follow_ups"
  | "intelligence"
  | "analytics"
  | "admin";

interface StaffAccess {
  dealership_id: string;
  role: "viewer" | "manager";
}

interface OverviewMetrics {
  dealership_id: string;
  leads_count: number;
  appointments_count: number;
  pending_tasks_count: number;
  agent_runs_count: number;
}

interface LeadRow {
  id: string;
  customer_name: string;
  customer_phone: string;
  customer_email?: string;
  intent_category?: string;
  preferred_vehicle?: string;
  budget_max?: number;
  status: string;
  notes?: string;
  conversation_summary?: string;
  created_at: string;
}

interface AppointmentRow {
  id: string;
  customer_name: string;
  customer_phone: string;
  vehicle_model: string;
  dealership_location: string;
  preferred_date: string;
  preferred_time_slot: string;
  status: string;
  notes?: string;
}

interface FollowUpRow {
  id: string;
  title: string;
  channel: string;
  status: string;
  retry_count: number;
  last_error?: string;
  created_at: string;
}

interface AgentRunRow {
  id: string;
  conversation_id: string;
  intent: string;
  active_agent: string;
  status: string;
  latency_ms?: number;
  created_at: string;
  tool_executions: { id: string; tool_name: string; status: string; duration_ms?: number }[];
}

interface ApprovalRow {
  id: string;
  action_type: string;
  resource_type: string;
  status: string;
  requested_by: string;
  reviewed_by?: string;
  created_at: string;
}

interface ProposalRow {
  id: string;
  proposal_type: string;
  title: string;
  rationale: string;
  target_component: string;
  status: string;
  reviewed_by?: string;
  review_notes?: string;
  created_at: string;
}

interface DiagnosticsPayload {
  app_env?: string;
  database_backend?: string;
  llm_provider?: string;
  qdrant_mode?: string;
  elevenlabs_configured?: boolean;
  staff_auth_configured?: boolean;
}

async function staffFetch<T>(
  path: string,
  token: string,
  init: RequestInit = {}
): Promise<{ data: T }> {
  const headers = new Headers(init.headers);
  headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const res = await fetch(`${API_V1_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const errJson = await res.json();
      if (errJson.detail) detail = String(errJson.detail);
    } catch {
      // Ignore parse failure
    }
    throw new Error(detail);
  }
  return res.json();
}

export function StaffPortal() {
  const [tokenInput, setTokenInput] = useState("");
  const [token, setToken] = useState<string | null>(null);
  const [access, setAccess] = useState<StaffAccess | null>(null);
  const [authError, setAuthError] = useState<string | null>(null);
  const [signingIn, setSigningIn] = useState(false);

  const [activeTab, setActiveTab] = useState<StaffTab>("overview");
  const [bannerError, setBannerError] = useState<string | null>(null);
  const [bannerNotice, setBannerNotice] = useState<string | null>(null);

  const [overview, setOverview] = useState<OverviewMetrics | null>(null);
  const [leads, setLeads] = useState<LeadRow[]>([]);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [appointments, setAppointments] = useState<AppointmentRow[]>([]);
  const [tasks, setTasks] = useState<FollowUpRow[]>([]);
  const [agentRuns, setAgentRuns] = useState<AgentRunRow[]>([]);
  const [approvals, setApprovals] = useState<ApprovalRow[]>([]);
  const [proposals, setProposals] = useState<ProposalRow[]>([]);
  const [diagnostics, setDiagnostics] = useState<DiagnosticsPayload | null>(null);
  const [readyStatus, setReadyStatus] = useState<string | null>(null);

  const [leadFilter, setLeadFilter] = useState<string>("all");
  const [inventorySearch, setInventorySearch] = useState("");
  const [vehicleModalOpen, setVehicleModalOpen] = useState(false);
  const [vehicleToEdit, setVehicleToEdit] = useState<Vehicle | null>(null);

  const verifyAndSetSession = useCallback(async (candidateToken: string) => {
    setSigningIn(true);
    setAuthError(null);
    try {
      const res = await staffFetch<StaffAccess>("/leads/access", candidateToken);
      window.sessionStorage.setItem("awy_staff_token", candidateToken);
      setToken(candidateToken);
      setAccess(res.data);
    } catch {
      window.sessionStorage.removeItem("awy_staff_token");
      setToken(null);
      setAccess(null);
      setAuthError("Unable to verify dealership staff credential.");
    } finally {
      setSigningIn(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      const stored = window.sessionStorage.getItem("awy_staff_token");
      if (stored) {
        void verifyAndSetSession(stored);
      }
    }, 0);
    return () => window.clearTimeout(timer);
  }, [verifyAndSetSession]);

  const loadWorkspaceData = useCallback(async (activeToken: string) => {
    setBannerError(null);
    try {
      const [
        ovRes,
        leadsRes,
        vehRes,
        aptsRes,
        tasksRes,
        runsRes,
        appRes,
        propRes,
        diagRes,
        readyRes,
      ] = await Promise.all([
        staffFetch<OverviewMetrics>("/operations/overview", activeToken),
        staffFetch<LeadRow[]>("/leads", activeToken),
        fetch(`${API_V1_BASE}/vehicles`).then((r) => r.json()),
        staffFetch<AppointmentRow[]>("/leads/appointments", activeToken),
        staffFetch<FollowUpRow[]>("/operations/tasks", activeToken),
        staffFetch<AgentRunRow[]>("/agents/runs?limit=30", activeToken),
        staffFetch<ApprovalRow[]>("/agents/approvals", activeToken),
        staffFetch<ProposalRow[]>("/operations/proposals", activeToken),
        fetch(`${API_V1_BASE}/health/diagnostics`).then((r) => r.json()),
        fetch(`${API_V1_BASE}/health/ready`).then((r) => r.json()),
      ]);
      setOverview(ovRes.data);
      setLeads(leadsRes.data || []);
      setVehicles(vehRes.data || []);
      setAppointments(aptsRes.data || []);
      setTasks(tasksRes.data || []);
      setAgentRuns(runsRes.data || []);
      setApprovals(appRes.data || []);
      setProposals(propRes.data || []);
      setDiagnostics(diagRes.data || null);
      setReadyStatus(readyRes.status || readyRes.data?.status || "ready");
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Failed to load dealership data.");
    }
  }, []);

  useEffect(() => {
    if (!token) return;
    const timer = window.setTimeout(() => {
      void loadWorkspaceData(token);
    }, 0);
    return () => window.clearTimeout(timer);
  }, [token, loadWorkspaceData]);

  const handleSignOut = () => {
    window.sessionStorage.removeItem("awy_staff_token");
    setToken(null);
    setAccess(null);
    setTokenInput("");
  };

  const handleLeadStatus = async (leadId: string, status: string) => {
    if (!token) return;
    try {
      const updated = await staffFetch<LeadRow>(`/leads/${leadId}/status`, token, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      });
      setLeads((prev) => prev.map((l) => (l.id === leadId ? updated.data : l)));
      setBannerNotice("Lead stage updated.");
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Lead update failed.");
    }
  };

  const handleAppointmentStatus = async (appointmentId: string, status: string) => {
    if (!token) return;
    try {
      const updated = await staffFetch<AppointmentRow>(
        `/leads/appointments/${appointmentId}/status`,
        token,
        {
          method: "PATCH",
          body: JSON.stringify({ status }),
        }
      );
      setAppointments((prev) => prev.map((a) => (a.id === appointmentId ? updated.data : a)));
      setBannerNotice(`Appointment transitioned to ${status.replace("_", " ")}.`);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Appointment update failed.");
    }
  };

  const handleProcessTasks = async () => {
    if (!token) return;
    try {
      const res = await staffFetch<{ completed: number; retried: number; dead_lettered: number }>(
        "/operations/tasks/process",
        token,
        { method: "POST" }
      );
      setBannerNotice(
        `Processed tasks — completed: ${res.data.completed}, retried: ${res.data.retried}, dead-lettered: ${res.data.dead_lettered}.`
      );
      await loadWorkspaceData(token);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Unable to process tasks.");
    }
  };

  const handleReviewApproval = async (approvalId: string, decision: "approved" | "rejected") => {
    if (!token) return;
    try {
      await staffFetch(`/agents/approvals/${approvalId}/review`, token, {
        method: "POST",
        body: JSON.stringify({ decision, execute_if_approved: true }),
      });
      setBannerNotice(`Approval ${decision}.`);
      await loadWorkspaceData(token);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Approval review failed.");
    }
  };

  const handleGenerateProposals = async () => {
    if (!token) return;
    try {
      const res = await staffFetch<ProposalRow[]>("/operations/proposals/generate", token, {
        method: "POST",
      });
      if ((res.data || []).length === 0) {
        setBannerNotice("No new negative feedback or failed tools require a draft proposal.");
      } else {
        setBannerNotice(`Generated ${res.data.length} draft improvement proposal(s).`);
      }
      await loadWorkspaceData(token);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Failed to generate proposals.");
    }
  };

  const handleReviewProposal = async (
    proposalId: string,
    decision: "approved" | "rejected" | "rolled_back"
  ) => {
    if (!token) return;
    try {
      await staffFetch(`/operations/proposals/${proposalId}/review`, token, {
        method: "POST",
        body: JSON.stringify({ decision }),
      });
      setBannerNotice(`Proposal marked ${decision}.`);
      await loadWorkspaceData(token);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Proposal review failed.");
    }
  };

  if (!token || !access) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-slate-50 px-4 py-12">
        <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-7 shadow-sm">
          <div className="flex items-center gap-3">
            <AwyLogoMark size={36} />
            <div>
              <h1 className="text-lg font-bold text-slate-900">AWY Dealership Portal</h1>
              <p className="text-xs text-slate-500">Authenticated Staff Operations Workspace</p>
            </div>
          </div>

          <form
            className="mt-6 space-y-4"
            onSubmit={(e) => {
              e.preventDefault();
              void verifyAndSetSession(tokenInput.trim());
            }}
          >
            <div>
              <label className="block text-xs font-medium text-slate-700">
                Dealership Staff Credential
              </label>
              <input
                type="password"
                value={tokenInput}
                onChange={(e) => setTokenInput(e.target.value)}
                required
                placeholder="Enter staff bearer token"
                className="mt-1.5 w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm text-slate-900 outline-none focus:border-slate-900"
              />
            </div>

            {authError && (
              <p role="alert" className="rounded-xl bg-rose-50 px-3 py-2 text-xs text-rose-700">
                {authError}
              </p>
            )}

            <button
              type="submit"
              disabled={signingIn}
              className="w-full rounded-xl bg-slate-900 py-2.5 text-sm font-semibold text-white transition hover:bg-slate-800 disabled:opacity-50"
            >
              {signingIn ? "Verifying Credential..." : "Sign In to Staff Portal"}
            </button>
          </form>

          <div className="mt-6 flex items-center justify-between border-t border-slate-100 pt-4 text-xs text-slate-500">
            <Link href="/" className="hover:text-slate-900">
              Back to Public Site
            </Link>
            <Link href="/assistant" className="hover:text-slate-900">
              Customer Assistant
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const tabs: { id: StaffTab; label: string }[] = [
    { id: "overview", label: "Overview" },
    { id: "leads", label: "Customers & Leads" },
    { id: "inventory", label: "Vehicle Inventory" },
    { id: "appointments", label: "Appointments" },
    { id: "follow_ups", label: "Follow-ups" },
    { id: "intelligence", label: "Agent Intelligence" },
    { id: "analytics", label: "Analytics" },
    { id: "admin", label: "Administration" },
  ];

  const isManager = access.role === "manager";
  const filteredLeads = leads.filter((l) => leadFilter === "all" || l.status === leadFilter);
  const filteredVehicles = vehicles.filter((v) =>
    `${v.make} ${v.model} ${v.variant}`.toLowerCase().includes(inventorySearch.toLowerCase())
  );

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-5 py-3.5 sm:px-8">
          <div className="flex items-center gap-3">
            <AwyLogoMark size={32} />
            <div>
              <p className="text-sm font-bold text-slate-900">AWY Dealership Operations</p>
              <p className="text-[11px] text-slate-500">
                Dealership: <span className="font-mono">{access.dealership_id}</span> • Role:{" "}
                <span className="font-semibold uppercase">{access.role}</span>
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5 text-xs">
            <button
              type="button"
              onClick={() => void loadWorkspaceData(token)}
              className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 font-medium text-slate-700 hover:bg-slate-50"
            >
              Refresh Data
            </button>
            <Link
              href="/assistant"
              className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 font-medium text-slate-700 hover:bg-slate-50"
            >
              Customer View
            </Link>
            <button
              type="button"
              onClick={handleSignOut}
              className="rounded-lg bg-slate-900 px-3 py-1.5 font-medium text-white hover:bg-slate-800"
            >
              Sign Out
            </button>
          </div>
        </div>

        <nav className="mx-auto flex max-w-7xl gap-1 overflow-x-auto px-5 pb-2.5 sm:px-8">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => {
                setActiveTab(tab.id);
                setBannerNotice(null);
              }}
              className={`shrink-0 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                activeTab === tab.id
                  ? "bg-slate-900 text-white"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </nav>
      </header>

      <main className="mx-auto max-w-7xl space-y-6 px-5 py-6 sm:px-8">
        {bannerError && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-700">
            {bannerError}
          </div>
        )}
        {bannerNotice && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs text-emerald-800">
            {bannerNotice}
          </div>
        )}

        {activeTab === "overview" && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-2xl border border-slate-200 bg-white p-5">
                <p className="text-xs font-medium text-slate-500">Captured Leads</p>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {overview?.leads_count ?? leads.length}
                </p>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-white p-5">
                <p className="text-xs font-medium text-slate-500">Test Drive Appointments</p>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {overview?.appointments_count ?? appointments.length}
                </p>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-white p-5">
                <p className="text-xs font-medium text-slate-500">Pending Follow-ups</p>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {overview?.pending_tasks_count ?? tasks.filter((t) => t.status === "pending").length}
                </p>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-white p-5">
                <p className="text-xs font-medium text-slate-500">Logged Agent Runs</p>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {overview?.agent_runs_count ?? agentRuns.length}
                </p>
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <h2 className="text-base font-semibold text-slate-900">
                Appointments Awaiting Confirmation
              </h2>
              {appointments.filter((a) =>
                ["requested", "pending_confirmation"].includes(a.status)
              ).length === 0 ? (
                <p className="mt-2 text-xs text-slate-500">
                  No customer test drive requests waiting for staff action.
                </p>
              ) : (
                <div className="mt-3 space-y-2">
                  {appointments
                    .filter((a) => ["requested", "pending_confirmation"].includes(a.status))
                    .slice(0, 5)
                    .map((a) => (
                      <div
                        key={a.id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-xs"
                      >
                        <div>
                          <span className="font-semibold text-slate-900">{a.customer_name}</span> •{" "}
                          {a.vehicle_model} • {a.preferred_date} ({a.preferred_time_slot})
                        </div>
                        {isManager && (
                          <div className="flex gap-2">
                            <button
                              type="button"
                              onClick={() => void handleAppointmentStatus(a.id, "confirmed")}
                              className="rounded-lg bg-emerald-700 px-3 py-1 font-medium text-white hover:bg-emerald-800"
                            >
                              Confirm
                            </button>
                            <button
                              type="button"
                              onClick={() => void handleAppointmentStatus(a.id, "rejected")}
                              className="rounded-lg border border-slate-300 bg-white px-3 py-1 font-medium text-slate-700 hover:bg-slate-100"
                            >
                              Decline
                            </button>
                          </div>
                        )}
                      </div>
                    ))}
                </div>
              )}
            </div>
          </div>
        )}

        {activeTab === "leads" && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-lg font-semibold text-slate-900">Customers &amp; Leads</h2>
              <select
                value={leadFilter}
                onChange={(e) => setLeadFilter(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800"
              >
                <option value="all">All Stages</option>
                <option value="new">New</option>
                <option value="contacted">Contacted</option>
                <option value="test_drive_booked">Test Drive Booked</option>
                <option value="won">Won</option>
                <option value="lost">Lost</option>
              </select>
            </div>

            {filteredLeads.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-8 text-center text-xs text-slate-500">
                No leads found for this dealership filter.
              </div>
            ) : (
              <div className="space-y-3">
                {filteredLeads.map((lead) => (
                  <div
                    key={lead.id}
                    className="rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <p className="text-sm font-semibold text-slate-900">{lead.customer_name}</p>
                        <p className="text-xs text-slate-500">
                          {lead.customer_phone}
                          {lead.customer_email ? ` • ${lead.customer_email}` : ""}
                          {lead.preferred_vehicle ? ` • Interest: ${lead.preferred_vehicle}` : ""}
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-700">
                          {lead.status}
                        </span>
                        {isManager && (
                          <select
                            aria-label={`Change status for ${lead.customer_name}`}
                            value={lead.status}
                            onChange={(e) => void handleLeadStatus(lead.id, e.target.value)}
                            className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs text-slate-800"
                          >
                            <option value="new">new</option>
                            <option value="contacted">contacted</option>
                            <option value="test_drive_booked">test_drive_booked</option>
                            <option value="won">won</option>
                            <option value="lost">lost</option>
                          </select>
                        )}
                      </div>
                    </div>
                    {lead.conversation_summary && (
                      <p className="mt-2 rounded-xl bg-slate-50 px-3 py-2 text-xs text-slate-700">
                        {lead.conversation_summary}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {activeTab === "inventory" && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-lg font-semibold text-slate-900">
                Vehicle Inventory ({vehicles.length})
              </h2>
              <div className="flex flex-wrap items-center gap-2">
                <input
                  type="text"
                  value={inventorySearch}
                  onChange={(e) => setInventorySearch(e.target.value)}
                  placeholder="Filter make or model..."
                  className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs outline-none focus:border-slate-900"
                />
                {isManager && (
                  <button
                    type="button"
                    onClick={() => {
                      setVehicleToEdit(null);
                      setVehicleModalOpen(true);
                    }}
                    className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
                  >
                    + Add Vehicle
                  </button>
                )}
              </div>
            </div>

            <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Vehicle</th>
                    <th className="px-4 py-3">Category</th>
                    <th className="px-4 py-3">Fuel / Trans</th>
                    <th className="px-4 py-3">Ex-Showroom</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filteredVehicles.map((v) => (
                    <tr key={v.id} className="hover:bg-slate-50/60">
                      <td className="px-4 py-3 font-medium text-slate-900">
                        {v.make} {v.model} <span className="text-slate-500">{v.variant}</span>
                      </td>
                      <td className="px-4 py-3 text-slate-600">{v.category}</td>
                      <td className="px-4 py-3 text-slate-600">
                        {v.fuel_type} • {v.transmission}
                      </td>
                      <td className="px-4 py-3 font-mono text-slate-800">
                        ₹{(v.ex_showroom_price / 100000).toFixed(2)} Lakh
                      </td>
                      <td className="px-4 py-3 text-right">
                        {isManager ? (
                          <button
                            type="button"
                            onClick={() => {
                              setVehicleToEdit(v);
                              setVehicleModalOpen(true);
                            }}
                            className="rounded-lg border border-slate-200 px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-100"
                          >
                            Edit
                          </button>
                        ) : (
                          <span className="text-slate-400">Read-only</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {activeTab === "appointments" && (
          <div className="space-y-4">
            <h2 className="text-lg font-semibold text-slate-900">Test Drive Appointments</h2>
            {appointments.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-8 text-center text-xs text-slate-500">
                No test drive requests recorded yet.
              </div>
            ) : (
              <div className="space-y-3">
                {appointments.map((apt) => (
                  <div
                    key={apt.id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4"
                  >
                    <div>
                      <p className="text-sm font-semibold text-slate-900">
                        {apt.customer_name} • {apt.vehicle_model}
                      </p>
                      <p className="text-xs text-slate-500">
                        {apt.customer_phone} • {apt.dealership_location} • {apt.preferred_date} (
                        {apt.preferred_time_slot})
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-700">
                        {apt.status}
                      </span>
                      {isManager && apt.status !== "completed" && apt.status !== "cancelled" && (
                        <>
                          {apt.status !== "confirmed" && (
                            <button
                              type="button"
                              onClick={() => void handleAppointmentStatus(apt.id, "confirmed")}
                              className="rounded-lg bg-emerald-700 px-2.5 py-1 text-xs font-medium text-white hover:bg-emerald-800"
                            >
                              Confirm
                            </button>
                          )}
                          {apt.status === "confirmed" && (
                            <button
                              type="button"
                              onClick={() => void handleAppointmentStatus(apt.id, "completed")}
                              className="rounded-lg bg-slate-900 px-2.5 py-1 text-xs font-medium text-white hover:bg-slate-800"
                            >
                              Complete
                            </button>
                          )}
                          <button
                            type="button"
                            onClick={() => void handleAppointmentStatus(apt.id, "cancelled")}
                            className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                          >
                            Cancel
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {activeTab === "follow_ups" && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-lg font-semibold text-slate-900">Follow-up Tasks</h2>
                <p className="text-xs text-slate-500">
                  Internal tasks complete inside AWY; external SMS/WhatsApp/email tasks report
                  honestly unless a provider is configured.
                </p>
              </div>
              {isManager && (
                <button
                  type="button"
                  onClick={() => void handleProcessTasks()}
                  className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
                >
                  Process Pending Tasks
                </button>
              )}
            </div>

            {tasks.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-8 text-center text-xs text-slate-500">
                No follow-up tasks queued.
              </div>
            ) : (
              <div className="space-y-2.5">
                {tasks.map((t) => (
                  <div
                    key={t.id}
                    className="rounded-2xl border border-slate-200 bg-white p-4 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-slate-900">{t.title}</span>
                      <span className="rounded-full bg-slate-100 px-2.5 py-0.5 font-medium text-slate-700">
                        {t.channel} • {t.status}
                      </span>
                    </div>
                    {t.last_error && <p className="mt-1.5 text-rose-700">{t.last_error}</p>}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {activeTab === "intelligence" && (
          <div className="space-y-6">
            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">
                    Governed Improvement Proposals
                  </h2>
                  <p className="text-xs text-slate-500">
                    Generated from persisted negative feedback and failed tools; requires manager
                    review before activation.
                  </p>
                </div>
                {isManager && (
                  <button
                    type="button"
                    onClick={() => void handleGenerateProposals()}
                    className="rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
                  >
                    Generate Drafts from Logs
                  </button>
                )}
              </div>

              {proposals.length === 0 ? (
                <p className="mt-3 text-xs text-slate-500">No improvement proposals recorded yet.</p>
              ) : (
                <div className="mt-4 space-y-3">
                  {proposals.map((p) => (
                    <div key={p.id} className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <p className="text-xs font-semibold text-slate-900">{p.title}</p>
                          <p className="mt-1 text-[11px] text-slate-600">{p.rationale}</p>
                        </div>
                        <span className="rounded-full bg-white px-2.5 py-0.5 text-[11px] font-medium text-slate-700">
                          {p.status}
                        </span>
                      </div>
                      {isManager && (
                        <div className="mt-3 flex flex-wrap gap-2">
                          {p.status === "draft" && (
                            <>
                              <button
                                type="button"
                                onClick={() => void handleReviewProposal(p.id, "approved")}
                                className="rounded-lg bg-emerald-700 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-emerald-800"
                              >
                                Approve
                              </button>
                              <button
                                type="button"
                                onClick={() => void handleReviewProposal(p.id, "rejected")}
                                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
                              >
                                Reject
                              </button>
                            </>
                          )}
                          {p.status === "approved" && (
                            <button
                              type="button"
                              onClick={() => void handleReviewProposal(p.id, "rolled_back")}
                              className="rounded-lg border border-amber-300 bg-amber-50 px-2.5 py-1 text-[11px] font-medium text-amber-800 hover:bg-amber-100"
                            >
                              Rollback
                            </button>
                          )}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <h2 className="text-base font-semibold text-slate-900">Human Approval Queue</h2>
              {approvals.length === 0 ? (
                <p className="mt-2 text-xs text-slate-500">No approval requests queued.</p>
              ) : (
                <div className="mt-3 space-y-2.5">
                  {approvals.map((a) => (
                    <div
                      key={a.id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-xs"
                    >
                      <div>
                        <span className="font-semibold text-slate-900">{a.action_type}</span> •{" "}
                        {a.resource_type} • Status: {a.status}
                      </div>
                      {isManager && a.status === "pending" && (
                        <div className="flex gap-2">
                          <button
                            type="button"
                            onClick={() => void handleReviewApproval(a.id, "approved")}
                            className="rounded-lg bg-emerald-700 px-2.5 py-1 font-medium text-white"
                          >
                            Approve &amp; Execute
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleReviewApproval(a.id, "rejected")}
                            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 font-medium text-slate-700"
                          >
                            Reject
                          </button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <h2 className="text-base font-semibold text-slate-900">Recent Agent Runs</h2>
              {agentRuns.length === 0 ? (
                <p className="mt-2 text-xs text-slate-500">No agent runs recorded yet.</p>
              ) : (
                <div className="mt-3 space-y-2">
                  {agentRuns.slice(0, 12).map((r) => (
                    <div
                      key={r.id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 px-3.5 py-2.5 text-xs"
                    >
                      <div>
                        <span className="font-semibold text-slate-900">{r.intent}</span> via{" "}
                        <span className="font-mono text-slate-600">{r.active_agent}</span>
                      </div>
                      <div className="text-slate-500">
                        {r.status} • {r.latency_ms ? `${Math.round(r.latency_ms)} ms` : "—"}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {activeTab === "analytics" && <AnalyticsView language="en" />}

        {activeTab === "admin" && (
          <div className="space-y-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <div className="flex items-center gap-2">
                <ShieldIcon className="h-4 w-4 text-slate-700" />
                <h2 className="text-base font-semibold text-slate-900">
                  System Diagnostics &amp; Security Readiness
                </h2>
              </div>
              <dl className="mt-4 grid grid-cols-1 gap-3 text-xs sm:grid-cols-2 lg:grid-cols-3">
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <dt className="text-slate-500">Environment</dt>
                  <dd className="mt-1 font-semibold text-slate-900">
                    {diagnostics?.app_env ?? "unknown"}
                  </dd>
                </div>
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <dt className="text-slate-500">Database Backend</dt>
                  <dd className="mt-1 font-semibold text-slate-900">
                    {diagnostics?.database_backend ?? "unknown"}
                  </dd>
                </div>
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <dt className="text-slate-500">Vector Store Mode</dt>
                  <dd className="mt-1 font-semibold text-slate-900">
                    {diagnostics?.qdrant_mode ?? "unknown"}
                  </dd>
                </div>
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <dt className="text-slate-500">LLM Provider</dt>
                  <dd className="mt-1 font-semibold text-slate-900">
                    {diagnostics?.llm_provider ?? "unknown"}
                  </dd>
                </div>
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <dt className="text-slate-500">ElevenLabs Voice</dt>
                  <dd className="mt-1 font-semibold text-slate-900">
                    {diagnostics?.elevenlabs_configured ? "Configured" : "Not configured"}
                  </dd>
                </div>
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <dt className="text-slate-500">Readiness Probe</dt>
                  <dd className="mt-1 font-semibold text-slate-900">{readyStatus ?? "unknown"}</dd>
                </div>
              </dl>
            </div>
          </div>
        )}
      </main>

      <VehicleAdminModal
        isOpen={vehicleModalOpen}
        onClose={() => setVehicleModalOpen(false)}
        vehicleToEdit={vehicleToEdit}
        onSaveSuccess={(saved) => {
          setVehicles((prev) => {
            const exists = prev.some((v) => v.id === saved.id);
            return exists ? prev.map((v) => (v.id === saved.id ? saved : v)) : [saved, ...prev];
          });
          setBannerNotice("Vehicle inventory updated.");
        }}
        onDeleteSuccess={(deletedId) => {
          setVehicles((prev) => prev.filter((v) => v.id !== deletedId));
          setBannerNotice("Vehicle deleted from inventory.");
        }}
      />
    </div>
  );
}
