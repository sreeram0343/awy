"use client";

import React, { useState, useEffect } from "react";
import { Vehicle } from "./VehicleCard";

interface DealershipCRMProps {
  language: "en" | "ml";
  prefilledVehicle?: Vehicle | null;
}

interface Lead {
  id: string;
  variant_id: string;
  vehicle_name: string;
  user_name: string;
  user_email: string;
  user_phone: string;
  state_code: string;
  dealership_id: string;
  computed_on_road_price: number;
  status: string;
  consent_given: boolean;
  notes?: string;
  created_at: string;
}

interface Appointment {
  id: string;
  customer_name: string;
  phone: string;
  vehicle: string;
  dealership: string;
  date: string;
  time_slot: string;
  status: string;
  sales_executive: string;
}

type Access = { dealership_id: string; role: "viewer" | "manager" };
const base = process.env.NEXT_PUBLIC_API_BASE_URL || (process.env.NODE_ENV === "development" ? "http://localhost:8000/api/v1" : "/api/v1");

async function crmRequest(path: string, token: string, init?: RequestInit) {
  const response = await fetch(base + "/leads" + path, {
    ...init, cache: "no-store", redirect: "error", signal: AbortSignal.timeout(10000),
    headers: { Authorization: "Bearer " + token, ...(init?.body ? { "Content-Type": "application/json" } : {}) },
  });
  if (!response.ok) throw new Error("Staff request failed (" + response.status + ")");
  return response.json();
}

export function DealershipCRM(props: DealershipCRMProps) {
  const [session, setSession] = useState<{ token: string; access: Access } | null>(null);
  const [error, setError] = useState("");
  if (session) return <><button className="m-4 underline" onClick={() => setSession(null)}>Sign out</button>
    <StaffWorkspace {...props} {...session} /></>;
  return <form className="mx-auto max-w-sm space-y-4 p-8" onSubmit={async event => {
    event.preventDefault();
    const token = String(new FormData(event.currentTarget).get("token") || "").trim();
    try {
      const result = await crmRequest("/access", token);
      setError("");
      setSession({ token, access: result.data });
    } catch { setError("Unable to sign in. Check your staff credential and connection."); }
  }}>
    <h1 className="text-xl font-semibold">Dealership staff sign-in</h1>
    <label className="block">Staff credential<input className="block w-full rounded border p-2" type="password" name="token" required /></label>
    <button className="rounded bg-zinc-900 px-4 py-2 text-white">Sign in</button>
    {error && <p role="alert">{error}</p>}
  </form>;
}

const StaffWorkspace: React.FC<DealershipCRMProps & { token: string; access: Access }> = ({
  language,
  prefilledVehicle, token, access,
}) => {
  const [leads, setLeads] = useState<Lead[]>([]);
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [loading, setLoading] = useState(true);

  // Appointment Booking Modal
  const [showApptModal, setShowApptModal] = useState(Boolean(prefilledVehicle) && access.role === "manager");
  const [custName, setCustName] = useState("");
  const [custPhone, setCustPhone] = useState("");
  const [error, setError] = useState("");
  const [vehicleModel, setVehicleModel] = useState(
    prefilledVehicle ? `${prefilledVehicle.make} ${prefilledVehicle.model}` : "Tata Nexon Fearless Plus"
  );
  const [preferredDate, setPreferredDate] = useState("");
  const [preferredTime, setPreferredTime] = useState("10:00 AM");
  const [apptSuccessMsg, setApptSuccessMsg] = useState("");

  // AI Handoff Summary Modal
  const [activeLeadForHandoff, setActiveLeadForHandoff] = useState<Lead | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([crmRequest("", token), crmRequest("/appointments", token)])
      .then(([leadList, calendar]) => {
        if (active) { setLeads(leadList.data); setAppointments(calendar.data); }
      })
      .catch(() => { if (active) setError("Unable to load dealership records. Sign in again or retry."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [token]);

  const handleStatusChange = async (leadId: string, status: string) => {
    try {
      const result = await crmRequest("/" + leadId + "/status", token, { method: "PATCH", body: JSON.stringify({ status }) });
      setLeads(prev => prev.map(lead => lead.id === leadId ? result.data : lead));
      setError("");
    } catch { setError("The lead update could not be verified. Reload to check its status."); }
  };

  const handleBookAppointment = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const json = await crmRequest("/appointments", token, {
        method: "POST",
        body: JSON.stringify({
          customer_name: custName,
          customer_phone: custPhone,
          vehicle_model: vehicleModel,
          dealership_location: access.dealership_id,
          preferred_date: preferredDate,
          preferred_time_slot: preferredTime,
        }),
      });
      setAppointments((prev) => [json.data, ...prev]);
      setApptSuccessMsg(
        language === "ml"
          ? "ടെസ്റ്റ് ഡ്രൈവ് അഭ്യർത്ഥന രേഖപ്പെടുത്തി."
          : "Test drive request recorded. Staff confirmation is pending."
      );
      setTimeout(() => {
        setShowApptModal(false);
        setApptSuccessMsg("");
        setCustName("");
        setCustPhone("");
      }, 1500);
    } catch {
      setError("Unable to verify the appointment request. Reload the calendar before retrying.");
      setShowApptModal(false);
    }
  };

  const filteredLeads = leads.filter((l) => {
    if (statusFilter !== "all" && l.status !== statusFilter) return false;
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      return (
        l.user_name.toLowerCase().includes(q) ||
        l.user_phone.toLowerCase().includes(q) ||
        l.vehicle_name.toLowerCase().includes(q)
      );
    }
    return true;
  });

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      {error && <p role="alert" className="mb-3 text-red-700">{error}</p>}
      {/* Header */}
      <div className="border-b border-zinc-200 pb-5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-zinc-950 sm:text-2xl">
            {language === "ml" ? "ഡീലർഷിപ്പ് CRM & ഓപ്പറേഷൻസ്" : "Dealership Operations & Lead Management"}
          </h1>
          <p className="mt-1 text-xs text-zinc-500">
            {language === "ml"
              ? "പരിശോധിച്ച ലീഡുകൾ, ടെസ്റ്റ് ഡ്രൈവ് ഷെഡ്യൂളുകൾ, കൺസൾട്ടന്റ് ഹാൻഡ്ഓഫ്"
              : "Qualified pipeline, automated test-drive dispatching, and AI sales executive briefings"}
          </p>
        </div>

        <button
          disabled={access.role !== "manager"} onClick={() => setShowApptModal(true)}
          className="rounded-md border border-zinc-900 bg-zinc-900 px-3.5 py-2 text-xs font-semibold text-white shadow-xs hover:bg-zinc-800 transition active:scale-98"
        >
          {language === "ml" ? "+ പുതിയ ടെസ്റ്റ് ഡ്രൈവ്" : "+ Schedule Test Drive"}
        </button>
      </div>

      {/* KPI Counters */}
      <div className="mt-6 grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="rounded-xl border border-zinc-200 bg-white p-4">
          <span className="text-[10px] font-semibold uppercase tracking-wider text-zinc-400">Total Leads</span>
          <p className="mt-1 text-2xl font-bold font-mono text-zinc-950">{leads.length}</p>
          <span className="text-[10px] text-emerald-600 font-medium">{leads.filter(lead => lead.consent_given).length} with recorded consent</span>
        </div>
        <div className="rounded-xl border border-zinc-200 bg-white p-4">
          <span className="text-[10px] font-semibold uppercase tracking-wider text-zinc-400">Scheduled Drives</span>
          <p className="mt-1 text-2xl font-bold font-mono text-zinc-950">{appointments.length}</p>
          <span className="text-[10px] text-zinc-500">{access.dealership_id}</span>
        </div>
        <div className="rounded-xl border border-zinc-200 bg-white p-4">
          <span className="text-[10px] font-semibold uppercase tracking-wider text-zinc-400">Pipeline Value</span>
          <p className="mt-1 text-2xl font-bold font-mono text-zinc-950">
            ₹{((leads.reduce((acc, l) => acc + (l.computed_on_road_price || 0), 0)) / 10000000).toFixed(2)} Cr
          </p>
          <span className="text-[10px] text-zinc-500">Indicative On-road Volume</span>
        </div>
        <div className="rounded-xl border border-zinc-200 bg-white p-4">
          <span className="text-[10px] font-semibold uppercase tracking-wider text-zinc-400">Awaiting confirmation</span>
          <p className="mt-1 text-2xl font-bold font-mono text-zinc-950">{appointments.filter(apt => apt.status === "requested").length}</p>
          <span className="text-[10px] text-emerald-600 font-medium">Appointment requests</span>
        </div>
      </div>

      {/* Main Sections: Tabs for Leads vs Appointments */}
      <div className="mt-8 grid grid-cols-1 lg:grid-cols-12 gap-8">
        {/* Left Column: Leads Table */}
        <div className="lg:col-span-8 space-y-4">
          <div className="rounded-xl border border-zinc-200 bg-white p-5 shadow-xs">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 border-b border-zinc-100 pb-4 mb-4">
              <div>
                <h2 className="text-sm font-bold text-zinc-900 tracking-tight">
                  {language === "ml" ? "യോഗ്യതയുള്ള ലീഡുകൾ" : "Qualified Customer Leads"}
                </h2>
                <p className="text-[11px] text-zinc-500">Real-time inquiries via AWY voice & digital consultation</p>
              </div>

              {/* Status and Search filters */}
              <div className="flex items-center space-x-2">
                <select
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                  className="rounded-md border border-zinc-200 bg-white px-2 py-1 text-xs text-zinc-700 focus:outline-none"
                >
                  <option value="all">All Statuses</option>
                  <option value="new">New</option>
                  <option value="sent">Sent</option>
                  <option value="contacted">Contacted</option>
                  <option value="test_drive_booked">Test Drive Booked</option>
                  <option value="won">Won / Purchased</option>
                </select>

                <input
                  type="text"
                  placeholder="Search name or phone..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="rounded-md border border-zinc-200 bg-white px-2.5 py-1 text-xs text-zinc-900 placeholder-zinc-400 focus:outline-none w-36"
                />
              </div>
            </div>

            {loading ? (
              <div className="py-8 text-center text-xs text-zinc-400">Loading leads...</div>
            ) : filteredLeads.length === 0 ? (
              <div className="py-8 text-center text-xs text-zinc-400">No leads found.</div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-zinc-100 text-[10px] font-semibold uppercase tracking-wider text-zinc-400">
                      <th className="py-2.5 px-3">Customer</th>
                      <th className="py-2.5 px-3">Vehicle Interest</th>
                      <th className="py-2.5 px-3">Budget / On-Road</th>
                      <th className="py-2.5 px-3">Pipeline Status</th>
                      <th className="py-2.5 px-3 text-right">Handoff</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-100">
                    {filteredLeads.map((lead) => (
                      <tr key={lead.id} className="hover:bg-zinc-50/50 transition">
                        <td className="py-3 px-3">
                          <span className="font-semibold text-zinc-900 block">{lead.user_name}</span>
                          <span className="text-[11px] text-zinc-500 font-mono block">{lead.user_phone}</span>
                        </td>
                        <td className="py-3 px-3">
                          <span className="font-medium text-zinc-800 block truncate max-w-[180px]">
                            {lead.vehicle_name}
                          </span>
                          <span className="text-[10px] text-zinc-400">State: {lead.state_code}</span>
                        </td>
                        <td className="py-3 px-3 font-mono font-medium text-zinc-900">
                          ₹{(lead.computed_on_road_price / 100000).toFixed(2)} L
                        </td>
                        <td className="py-3 px-3">
                          <select
                            value={lead.status}
                            disabled={access.role !== "manager"} onChange={(e) => handleStatusChange(lead.id, e.target.value)}
                            className="rounded border border-zinc-200 bg-white px-2 py-0.5 text-[11px] font-medium text-zinc-700"
                          >
                            <option value="new">New</option>
                            <option value="sent">Sent</option>
                            <option value="contacted">Contacted</option>
                            <option value="test_drive_booked">Test Drive Booked</option>
                            <option value="won">Won</option>
                          </select>
                        </td>
                        <td className="py-3 px-3 text-right">
                          <button
                            onClick={() => setActiveLeadForHandoff(lead)}
                            className="rounded border border-zinc-200 bg-white px-2 py-1 text-[11px] font-medium text-zinc-700 hover:border-zinc-400 transition"
                          >
                            View Brief
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>

        {/* Right Column: Scheduled Test Drives */}
        <div className="lg:col-span-4 space-y-4">
          <div className="rounded-xl border border-zinc-200 bg-white p-5 shadow-xs">
            <div className="flex items-center justify-between border-b border-zinc-100 pb-3 mb-4">
              <div>
                <h2 className="text-sm font-bold text-zinc-900 tracking-tight">
                  {language === "ml" ? "ടെസ്റ്റ് ഡ്രൈവ് ഷെഡ്യൂൾ" : "Test Drive Calendar"}
                </h2>
                <p className="text-[11px] text-zinc-500">Upcoming showroom appointments</p>
              </div>
              <span className="rounded-full bg-zinc-100 px-2 py-0.5 text-[10px] font-bold text-zinc-700">
                {appointments.length}
              </span>
            </div>

            <div className="space-y-3">
              {appointments.map((apt) => (
                <div
                  key={apt.id}
                  className="rounded-lg border border-zinc-100 bg-zinc-50/70 p-3 text-xs space-y-1.5"
                >
                  <div className="flex justify-between items-start">
                    <div>
                      <span className="font-semibold text-zinc-900 block">{apt.customer_name}</span>
                      <span className="text-[11px] text-zinc-500 font-mono">{apt.phone}</span>
                    </div>
                    <span className="rounded bg-emerald-50 text-emerald-700 border border-emerald-200 px-1.5 py-0.5 text-[10px] font-medium">
                      {apt.status}
                    </span>
                  </div>

                  <div className="border-t border-zinc-200/60 pt-1.5 flex justify-between text-[11px] text-zinc-600">
                    <span>Vehicle: <strong className="text-zinc-900">{apt.vehicle}</strong></span>
                  </div>

                  <div className="flex justify-between text-[11px] text-zinc-500">
                    <span>{apt.date} • {apt.time_slot}</span>
                    <span className="text-zinc-700">Rep: {apt.sales_executive || "Unassigned"}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* AI Customer Handoff Brief Modal */}
      {activeLeadForHandoff && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-zinc-950/40 backdrop-blur-xs p-4">
          <div className="w-full max-w-md rounded-xl border border-zinc-200 bg-white p-6 shadow-xl text-xs space-y-4">
            <div className="flex justify-between items-start border-b border-zinc-100 pb-3">
              <div>
                <span className="text-[10px] font-semibold text-zinc-400 uppercase tracking-wider">
                  AI Dealership Handoff Brief
                </span>
                <h3 className="text-sm font-bold text-zinc-950">
                  {activeLeadForHandoff.user_name}
                </h3>
              </div>
              <button
                onClick={() => setActiveLeadForHandoff(null)}
                className="text-zinc-400 hover:text-zinc-600"
              >
                ✕
              </button>
            </div>

            <div className="rounded-lg border border-zinc-100 bg-zinc-50 p-3 space-y-2">
              <div>
                <span className="font-semibold text-zinc-800 block">Identified Intent & Model:</span>
                <p className="text-zinc-600">{activeLeadForHandoff.vehicle_name}</p>
              </div>
              <div>
                <span className="font-semibold text-zinc-800 block">Financial Readiness:</span>
                <p className="text-zinc-600">
                  On-road estimate: ₹{(activeLeadForHandoff.computed_on_road_price / 100000).toFixed(2)} Lakh.
                </p>
              </div>
              <div>
                <span className="font-semibold text-zinc-800 block">Recorded notes:</span>
                <p className="text-zinc-600">
                  {activeLeadForHandoff.notes || "No consultant notes recorded."}
                </p>
              </div>
              <div>
                <span className="font-semibold text-zinc-800 block">Compliance Status:</span>
                <span className="text-emerald-700 font-medium">{activeLeadForHandoff.consent_given ? "Consent recorded" : "Consent missing"}</span>
              </div>
            </div>

            <div className="flex justify-end pt-2">
              <button
                onClick={() => setActiveLeadForHandoff(null)}
                className="rounded-md border border-zinc-900 bg-zinc-900 px-4 py-1.5 text-xs font-semibold text-white hover:bg-zinc-800"
              >
                Close Brief
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Book Test Drive Modal */}
      {showApptModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-zinc-950/40 backdrop-blur-xs p-4">
          <div className="w-full max-w-md rounded-xl border border-zinc-200 bg-white p-6 shadow-xl text-xs space-y-4">
            <div className="flex justify-between items-start border-b border-zinc-100 pb-3">
              <div>
                <h3 className="text-sm font-bold text-zinc-950">
                  {language === "ml" ? "ടെസ്റ്റ് ഡ്രൈവ് ഷെഡ്യൂൾ ചെയ്യുക" : "Schedule Test Drive Slot"}
                </h3>
                <p className="text-[11px] text-zinc-500">{access.dealership_id}</p>
              </div>
              <button
                onClick={() => setShowApptModal(false)}
                className="text-zinc-400 hover:text-zinc-600"
              >
                ✕
              </button>
            </div>

            {apptSuccessMsg ? (
              <div className="py-6 text-center text-xs text-emerald-600 font-medium">
                {apptSuccessMsg}
              </div>
            ) : (
              <form onSubmit={handleBookAppointment} className="space-y-3.5">
                <div>
                  <label className="block font-medium text-zinc-700 mb-1">Customer Name</label>
                  <input
                    type="text"
                    required
                    value={custName}
                    onChange={(e) => setCustName(e.target.value)}
                    placeholder="e.g. Ananya Menon"
                    className="w-full rounded-md border border-zinc-200 px-3 py-2 text-xs focus:border-zinc-900 focus:outline-none"
                  />
                </div>

                <div>
                  <label className="block font-medium text-zinc-700 mb-1">Mobile Number</label>
                  <input
                    type="tel"
                    required
                    value={custPhone}
                    onChange={(e) => setCustPhone(e.target.value)}
                    placeholder="+91 94470 12345"
                    className="w-full rounded-md border border-zinc-200 px-3 py-2 text-xs focus:border-zinc-900 focus:outline-none"
                  />
                </div>

                <div>
                  <label className="block font-medium text-zinc-700 mb-1">Vehicle Model</label>
                  <input
                    type="text"
                    required
                    value={vehicleModel}
                    onChange={(e) => setVehicleModel(e.target.value)}
                    className="w-full rounded-md border border-zinc-200 px-3 py-2 text-xs focus:border-zinc-900 focus:outline-none"
                  />
                </div>

                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="block font-medium text-zinc-700 mb-1">Preferred Date</label>
                    <input
                      type="date"
                      required
                      value={preferredDate}
                      onChange={(e) => setPreferredDate(e.target.value)}
                      className="w-full rounded-md border border-zinc-200 px-3 py-2 text-xs focus:border-zinc-900 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="block font-medium text-zinc-700 mb-1">Time Slot</label>
                    <select
                      value={preferredTime}
                      onChange={(e) => setPreferredTime(e.target.value)}
                      className="w-full rounded-md border border-zinc-200 px-3 py-2 text-xs focus:border-zinc-900 focus:outline-none"
                    >
                      <option value="10:00 AM">10:00 AM</option>
                      <option value="11:30 AM">11:30 AM</option>
                      <option value="02:30 PM">02:30 PM</option>
                      <option value="04:00 PM">04:00 PM</option>
                      <option value="05:30 PM">05:30 PM</option>
                    </select>
                  </div>
                </div>

                <div className="pt-2 flex space-x-2">
                  <button
                    type="button"
                    onClick={() => setShowApptModal(false)}
                    className="flex-1 rounded-md border border-zinc-200 py-2 text-xs font-medium text-zinc-600 hover:bg-zinc-50"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="flex-1 rounded-md border border-zinc-900 bg-zinc-900 py-2 text-xs font-medium text-white hover:bg-zinc-800"
                  >
                    Request appointment
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
