"use client";

import React, { useState } from "react";
import { API_V1_BASE } from "../lib/api";
import { useAuth } from "./AuthProvider";

interface CustomerTestDrivesViewProps {
  language: "en" | "ml";
}

interface SubmittedRequest {
  id: string;
  vehicle: string;
  dealership: string;
  date: string;
  time_slot: string;
  status: string;
}

export const CustomerTestDrivesView: React.FC<CustomerTestDrivesViewProps> = ({
  language,
}) => {
  const { user } = useAuth();
  const [selectedVehicle, setSelectedVehicle] = useState("");
  const [dealershipId, setDealershipId] = useState("apex-kerala-01");
  const [preferredDate, setPreferredDate] = useState(
    () => new Date(Date.now() + 86400_000).toISOString().slice(0, 10)
  );
  const [preferredSlot, setPreferredSlot] = useState("10:00 AM");
  const [customerName, setCustomerName] = useState(user?.name || "");
  const [customerPhone, setCustomerPhone] = useState("");
  const [customerEmail, setCustomerEmail] = useState(user?.email || "");
  const [consentGiven, setConsentGiven] = useState(false);
  const [leadContact, setLeadContact] = useState(false);

  const [availabilityStatus, setAvailabilityStatus] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [requests, setRequests] = useState<SubmittedRequest[]>([]);

  const locations: Record<string, string> = {
    "apex-kerala-01": "Apex Motors Kochi (Edappally Hub)",
    "apex-kerala-02": "Apex Motors Trivandrum (NH Bypass)",
    "apex-kerala-03": "Apex Motors Calicut (Mavoor Road)",
  };

  const handleCheckAvailability = async () => {
    setErrorMsg(null);
    setAvailabilityStatus("Checking dealership calendar...");
    try {
      const params = new URLSearchParams({
        vehicle_model: selectedVehicle.trim(),
        preferred_date: preferredDate,
        preferred_time_slot: preferredSlot,
        dealership_id: dealershipId,
        dealership_location: locations[dealershipId] || "Apex Motors Kochi Central",
      });
      const res = await fetch(`${API_V1_BASE}/leads/appointments/availability?${params.toString()}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const json = await res.json();
      setAvailabilityStatus(
        json.data?.available
          ? `Slot available on ${preferredDate} at ${preferredSlot}.`
          : `Slot on ${preferredDate} at ${preferredSlot} is already reserved. Please select another slot.`
      );
    } catch {
      setAvailabilityStatus(null);
      setErrorMsg("Unable to verify slot availability with backend.");
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!customerName.trim() || !customerPhone.trim() || !consentGiven) {
      setErrorMsg("Please enter your name, phone number, and explicit consent.");
      return;
    }
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const res = await fetch(`${API_V1_BASE}/leads/appointments/request`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          customer_name: customerName.trim(),
          customer_phone: customerPhone.trim(),
          customer_email: customerEmail.trim() || null,
          vehicle_model: selectedVehicle.trim(),
          dealership_id: dealershipId,
          dealership_location: locations[dealershipId] || "Apex Motors Kochi Central",
          preferred_date: preferredDate,
          preferred_time_slot: preferredSlot,
          consent_given: consentGiven,
          lead_contact: leadContact,
        }),
      });
      const json = await res.json().catch(() => ({}));
      if (!res.ok) {
        setErrorMsg(json?.detail || `Failed to submit request (${res.status}).`);
        return;
      }
      const apt = json.data;
      setRequests((prev) => [
        {
          id: apt.id,
          vehicle: apt.vehicle,
          dealership: apt.dealership,
          date: apt.date,
          time_slot: apt.time_slot,
          status: apt.status,
        },
        ...prev,
      ]);
      setAvailabilityStatus(
        `Request submitted with status '${apt.status}'. Dealership staff will review and confirm.`
      );
    } catch {
      setErrorMsg("Unable to reach booking backend.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="border-b border-slate-200 pb-5">
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          {language === "ml" ? "ടെസ്റ്റ് ഡ്രൈവ് അഭ്യർത്ഥന" : "Test Drive Requests"}
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Check real dealership slot availability and submit a consented test-drive request.
        </p>
      </div>

      <div className="mt-6 grid grid-cols-1 gap-8 lg:grid-cols-12">
        <form
          onSubmit={handleSubmit}
          className="lg:col-span-7 space-y-4 rounded-2xl border border-slate-200 bg-white p-6 text-xs"
        >
          {errorMsg && (
            <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-red-700">
              {errorMsg}
            </div>
          )}
          {availabilityStatus && (
            <div className="rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-2 text-indigo-800">
              {availabilityStatus}
            </div>
          )}

          <div>
            <label className="mb-1 block font-semibold text-slate-700" htmlFor="requested-model">Vehicle model</label>
            <input id="requested-model" required maxLength={120} value={selectedVehicle}
              onChange={event => setSelectedVehicle(event.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-white p-2.5 text-slate-800" />
          </div>

          <div>
            <label className="mb-1 block font-semibold text-slate-700">Dealership Location</label>
            <select
              value={dealershipId}
              onChange={(e) => setDealershipId(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-white p-2.5 text-slate-800"
            >
              {Object.entries(locations).map(([id, name]) => (
                <option key={id} value={id}>
                  {name}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className="mb-1 block font-semibold text-slate-700">Preferred Date</label>
              <input
                type="date"
                value={preferredDate}
                onChange={(e) => setPreferredDate(e.target.value)}
                required
                className="w-full rounded-xl border border-slate-200 p-2.5 text-slate-800"
              />
            </div>
            <div>
              <label className="mb-1 block font-semibold text-slate-700">Time Slot</label>
              <select
                value={preferredSlot}
                onChange={(e) => setPreferredSlot(e.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-white p-2.5 text-slate-800"
              >
                <option value="10:00 AM">10:00 AM</option>
                <option value="11:30 AM">11:30 AM</option>
                <option value="02:30 PM">02:30 PM</option>
                <option value="04:30 PM">04:30 PM</option>
              </select>
            </div>
            <div className="flex items-end">
              <button
                type="button"
                disabled={!selectedVehicle.trim() || !preferredDate}
                onClick={() => void handleCheckAvailability()}
                className="w-full rounded-xl border border-slate-300 bg-slate-50 py-2.5 font-semibold text-slate-700 hover:bg-slate-100"
              >
                Check Slot
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className="mb-1 block font-semibold text-slate-700">Full Name</label>
              <input
                type="text"
                required
                value={customerName}
                onChange={(e) => setCustomerName(e.target.value)}
                placeholder="Your full name"
                className="w-full rounded-xl border border-slate-200 p-2.5 text-slate-800"
              />
            </div>
            <div>
              <label className="mb-1 block font-semibold text-slate-700">Phone</label>
              <input
                type="tel"
                required
                value={customerPhone}
                onChange={(e) => setCustomerPhone(e.target.value)}
                placeholder="+91 98470 00000"
                className="w-full rounded-xl border border-slate-200 p-2.5 text-slate-800"
              />
            </div>
            <div>
              <label className="mb-1 block font-semibold text-slate-700">Email (optional)</label>
              <input
                type="email"
                value={customerEmail}
                onChange={(e) => setCustomerEmail(e.target.value)}
                placeholder="name@example.com"
                className="w-full rounded-xl border border-slate-200 p-2.5 text-slate-800"
              />
            </div>
          </div>

          <label className="flex items-start space-x-2 rounded-xl border border-slate-100 bg-slate-50 p-3 cursor-pointer">
            <input
              type="checkbox"
              checked={consentGiven}
              onChange={(e) => setConsentGiven(e.target.checked)}
              className="mt-0.5 h-4 w-4 rounded border-slate-300 text-indigo-600"
            />
            <span className="text-[11px] text-slate-600 leading-tight">
              I provide consent for the selected dealership to store my contact details and coordinate this test-drive request.
            </span>
          </label>

          <label className="flex items-center gap-2 text-xs text-slate-600">
            <input type="checkbox" checked={leadContact} onChange={event => setLeadContact(event.target.checked)} />
            I also consent to a sales follow-up about this vehicle (optional).
          </label>
          <button
            type="submit"
            disabled={submitting || !consentGiven || !selectedVehicle.trim() || !preferredDate}
            className="w-full rounded-xl bg-indigo-600 py-2.5 font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {submitting ? "Submitting Request..." : "Submit Test-Drive Request"}
          </button>
        </form>

        <div className="lg:col-span-5 space-y-4">
          <div className="rounded-2xl border border-slate-200 bg-white p-5">
            <h2 className="text-sm font-bold text-slate-900">Your Session Requests</h2>
            <p className="mt-1 text-xs text-slate-500">
              Requests start in <code className="font-mono">requested</code> status until confirmed by a dealership manager.
            </p>
            {requests.length === 0 ? (
              <p className="mt-4 text-xs text-slate-400">No test-drive requests submitted in this session.</p>
            ) : (
              <div className="mt-4 space-y-3">
                {requests.map((r) => (
                  <div key={r.id} className="rounded-xl border border-slate-200 p-3 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-slate-900">{r.vehicle}</span>
                      <span className="rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-800">
                        {r.status}
                      </span>
                    </div>
                    <p className="mt-1 text-slate-500">
                      {r.dealership} • {r.date} at {r.time_slot}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
