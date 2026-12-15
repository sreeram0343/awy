"use client";

import React, { useRef, useState } from "react";
import type { Vehicle } from "../lib/vehicle";
import { CheckIcon } from "./AwyIcons";
import { API_V1_BASE } from "../lib/api";

interface TestDriveModalProps {
  vehicle: Vehicle | null;
  isOpen: boolean;
  onClose: () => void;
  language: "en" | "ml";
}

export const TestDriveModal: React.FC<TestDriveModalProps> = ({
  vehicle,
  isOpen,
  onClose,
  language,
}) => {
  const [userName, setUserName] = useState("");
  const [userPhone, setUserPhone] = useState("");
  const [userEmail, setUserEmail] = useState("");
  const [dealershipId, setDealershipId] = useState("apex-kerala-01");
  const [preferredDate, setPreferredDate] = useState("");
  const [leadContact, setLeadContact] = useState(false);
  const requestKey = useRef("");
  const [preferredSlot, setPreferredSlot] = useState("10:00 AM");
  const [consentGiven, setConsentGiven] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [bookingStatus, setBookingStatus] = useState<string>("requested");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  if (!isOpen || !vehicle) return null;

  const dealershipLocations: Record<string, string> = {
    "apex-kerala-01": "Apex Motors Kochi (Edappally Hub)",
    "apex-kerala-02": "Apex Motors Trivandrum (NH Bypass)",
    "apex-kerala-03": "Apex Motors Calicut (Mavoor Road)",
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!userName.trim() || !userPhone.trim() || !consentGiven) {
      setErrorMsg("Name, phone number, and explicit consent are required.");
      return;
    }

    setLoading(true);
    setErrorMsg(null);
    try {
      requestKey.current ||= crypto.randomUUID();
      const res = await fetch(`${API_V1_BASE}/leads/appointments/request`, {
        method: "POST",
        headers: { "X-Idempotency-Key": requestKey.current, "Content-Type": "application/json" },
        body: JSON.stringify({
          customer_name: userName.trim(),
          customer_phone: userPhone.trim(),
          customer_email: userEmail.trim() || null,
          vehicle_model: `${vehicle.make} ${vehicle.model} ${vehicle.variant}`,
          dealership_id: dealershipId,
          dealership_location: dealershipLocations[dealershipId] || "Apex Motors Kochi Central",
          preferred_date: preferredDate,
          preferred_time_slot: preferredSlot,
          consent_given: consentGiven,
          variant_id: vehicle.id,
          lead_contact: leadContact,
          notes: `Requested via web catalog for ${vehicle.transmission} ${vehicle.fuel_type}.`,
        }),
      });
      const json = await res.json().catch(() => ({}));
      if (!res.ok) {
        setErrorMsg(typeof json?.detail === "string" ? json.detail : `Failed to submit request (${res.status}).`);
        return;
      }
      setBookingStatus(json?.data?.status || "requested");
      setSubmitted(true);
    } catch {
      setErrorMsg("Unable to reach the AWY booking service. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  const handleClose = () => {
    requestKey.current = "";
    setConsentGiven(false);
    setLeadContact(false);
    setSubmitted(false);
    setErrorMsg(null);
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div onClick={handleClose} className="fixed inset-0 bg-slate-900/40 backdrop-blur-xs" />

      <div className="relative w-full max-w-md max-h-[90vh] overflow-y-auto rounded-3xl border border-slate-200 bg-white p-6 shadow-2xl z-10 animate-in fade-in zoom-in-95">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div>
            <h3 className="text-base font-bold text-slate-900">
              {language === "ml" ? "ടെസ്റ്റ് ഡ്രൈവ് അഭ്യർത്ഥന" : "Request Test Drive"}
            </h3>
            <p className="text-xs text-slate-400">
              {vehicle.make} {vehicle.model} • {vehicle.variant}
            </p>
          </div>
          <button onClick={handleClose} className="rounded-lg p-1 text-slate-400 hover:bg-slate-100">
            ✕
          </button>
        </div>

        {submitted ? (
          <div className="py-8 text-center space-y-3">
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
              <CheckIcon className="h-8 w-8" />
            </div>
            <h4 className="text-base font-bold text-slate-900">
              Test Drive Request Submitted ({bookingStatus})
            </h4>
            <p className="text-xs text-slate-500 max-w-xs mx-auto leading-relaxed">
              Your request for <strong>{vehicle.make} {vehicle.model}</strong> on{" "}
              <strong>{preferredDate}</strong> ({preferredSlot}) has been recorded with status{" "}
              <strong>{bookingStatus}</strong>. Dealership staff will review and confirm availability.
            </p>
            <div className="pt-2">
              <button
                onClick={handleClose}
                className="rounded-xl bg-blue-600 px-6 py-2 text-xs font-semibold text-white shadow-xs hover:bg-blue-700"
              >
                Done
              </button>
            </div>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="mt-4 space-y-3.5 text-xs text-slate-700">
            {errorMsg && (
              <div className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                {errorMsg}
              </div>
            )}

            <div>
              <label className="font-semibold text-slate-700 block mb-1">Full Name</label>
              <input
                type="text"
                required
                placeholder="Enter your full name"
                value={userName}
                onChange={(e) => setUserName(e.target.value)}
                className="w-full rounded-xl border border-slate-200 p-2.5 text-slate-800"
              />
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="font-semibold text-slate-700 block mb-1">Phone Number</label>
                <input
                  type="text"
                  required
                  placeholder="+91 98470 00000"
                  value={userPhone}
                  onChange={(e) => setUserPhone(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 p-2.5 text-slate-800 font-mono"
                />
              </div>
              <div>
                <label className="font-semibold text-slate-700 block mb-1">Email Address</label>
                <input
                  type="email"
                  placeholder="name@example.com"
                  value={userEmail}
                  onChange={(e) => setUserEmail(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 p-2.5 text-slate-800"
                />
              </div>
            </div>

            <div>
              <label className="font-semibold text-slate-700 block mb-1">Kerala Dealership Hub</label>
              <select
                value={dealershipId}
                onChange={(e) => setDealershipId(e.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-white p-2.5 text-slate-800"
              >
                <option value="apex-kerala-01">Apex Motors Cochin (Edappally Hub)</option>
                <option value="apex-kerala-02">Apex Motors Trivandrum (NH Bypass)</option>
                <option value="apex-kerala-03">Apex Motors Calicut (Mavoor Road)</option>
              </select>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="font-semibold text-slate-700 block mb-1">Preferred Date</label>
                <input
                  type="date"
                  required
                  value={preferredDate}
                  onChange={(e) => setPreferredDate(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 p-2.5 text-slate-800"
                />
              </div>
              <div>
                <label className="font-semibold text-slate-700 block mb-1">Time Slot</label>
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
            </div>

            <div className="flex items-start space-x-2 pt-1">
              <input
                type="checkbox"
                id="consent-check"
                checked={consentGiven}
                onChange={(e) => setConsentGiven(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
              />
              <label htmlFor="consent-check" className="text-[11px] text-slate-500 leading-tight cursor-pointer">
                I provide consent for Apex Motors to process my contact details to coordinate this test drive request.
              </label>
            </div>

            <label className="flex items-start gap-2 text-xs text-slate-600">
              <input type="checkbox" checked={leadContact} onChange={(e) => setLeadContact(e.target.checked)} />
              I also consent to a sales follow-up about this vehicle (optional).
            </label>
            <div className="mt-5 flex justify-end space-x-2 pt-2 border-t border-slate-100">
              <button
                type="button"
                onClick={handleClose}
                className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={loading || !consentGiven}
                className="rounded-xl bg-blue-600 px-5 py-2 text-xs font-semibold text-white shadow-xs hover:bg-blue-700 disabled:opacity-50"
              >
                {loading ? "Submitting..." : "Submit Request"}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
};
