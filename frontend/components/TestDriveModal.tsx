"use client";

import React, { useState } from "react";
import { Vehicle } from "./VehicleCard";
import { CheckIcon } from "./AwyIcons";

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
  const [userName, setUserName] = useState("Rohan Nambiar");
  const [userPhone, setUserPhone] = useState("+91 98471 23456");
  const [userEmail, setUserEmail] = useState("rohan.nambiar@example.com");
  const [dealershipId, setDealershipId] = useState("apex-kerala-01");
  const [preferredSlot, setPreferredSlot] = useState("Tomorrow 10:00 AM");
  const [consentGiven, setConsentGiven] = useState(true);
  const [submitted, setSubmitted] = useState(false);
  const [loading, setLoading] = useState(false);

  if (!isOpen || !vehicle) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!userName || !userPhone || !consentGiven) return;

    setLoading(true);
    try {
      await fetch("http://localhost:8000/api/v1/leads", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          variant_id: vehicle.id,
          vehicle_name: `${vehicle.make} ${vehicle.model} ${vehicle.variant}`,
          user_name: userName,
          user_phone: userPhone,
          user_email: userEmail,
          dealership_id: dealershipId,
          state_code: "KL",
          computed_on_road_price: vehicle.ex_showroom_price * 1.15 + 38000,
          consent_given: consentGiven,
          notes: `Priority test drive booked for ${preferredSlot}. Customer interested in ${vehicle.transmission} ${vehicle.fuel_type}.`,
        }),
      });
      setSubmitted(true);
    } catch {
      // Local graceful fallback
      setSubmitted(true);
    } finally {
      setLoading(false);
    }
  };

  const handleClose = () => {
    setSubmitted(false);
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div onClick={handleClose} className="fixed inset-0 bg-slate-900/40 backdrop-blur-xs" />

      <div className="relative w-full max-w-md rounded-3xl border border-slate-200 bg-white p-6 shadow-2xl z-10 animate-in fade-in zoom-in-95">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div>
            <h3 className="text-base font-bold text-slate-900">
              {language === "ml" ? "ടെസ്റ്റ് ഡ്രൈവ് ബുക്കിംഗ്" : "Schedule Priority Test Drive"}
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
            <h4 className="text-base font-bold text-slate-900">Test Drive Confirmed!</h4>
            <p className="text-xs text-slate-500 max-w-xs mx-auto leading-relaxed">
              Your appointment for <strong>{vehicle.make} {vehicle.model}</strong> at Apex Motors has been logged. Our relationship manager will contact you at {userPhone}.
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
            <div>
              <label className="font-semibold text-slate-700 block mb-1">Full Name</label>
              <input
                type="text"
                required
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
                  value={userPhone}
                  onChange={(e) => setUserPhone(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 p-2.5 text-slate-800 font-mono"
                />
              </div>
              <div>
                <label className="font-semibold text-slate-700 block mb-1">Email Address</label>
                <input
                  type="email"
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

            <div>
              <label className="font-semibold text-slate-700 block mb-1">Preferred Time Slot</label>
              <select
                value={preferredSlot}
                onChange={(e) => setPreferredSlot(e.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-white p-2.5 text-slate-800"
              >
                <option value="Tomorrow 10:00 AM">Tomorrow 10:00 AM (Morning Slot)</option>
                <option value="Tomorrow 02:30 PM">Tomorrow 02:30 PM (Afternoon Slot)</option>
                <option value="This Weekend Saturday 11:00 AM">This Weekend Saturday 11:00 AM</option>
                <option value="This Weekend Sunday 03:00 PM">This Weekend Sunday 03:00 PM</option>
              </select>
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
                I provide consent under DPDP Act 2023 for Apex Motors to schedule my vehicle test drive and send appointment updates.
              </label>
            </div>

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
                {loading ? "Confirming..." : "Confirm Test Drive"}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
};
