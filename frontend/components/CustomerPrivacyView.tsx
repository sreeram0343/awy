"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { API_V1_BASE } from "../lib/api";
import { useAuth } from "./AuthProvider";

interface CustomerPrivacyViewProps {
  onOpenVoiceSettings: () => void;
}

interface PreferenceItem {
  key: string;
  value: { value?: unknown } | unknown;
  source: string;
  updated_at: string;
}

export const CustomerPrivacyView: React.FC<CustomerPrivacyViewProps> = ({
  onOpenVoiceSettings,
}) => {
  const { user } = useAuth();
  const [name, setName] = useState(user?.name || "");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState(user?.email || "");
  const [customerId, setCustomerId] = useState<string | null>(null);
  const [consentActive, setConsentActive] = useState(false);
  const [preferences, setPreferences] = useState<PreferenceItem[]>([]);

  const [prefKey, setPrefKey] = useState("budget_max_inr");
  const [prefValue, setPrefValue] = useState("1500000");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadMemory = useCallback(async (cid: string) => {
    try {
      const res = await fetch(
        `${API_V1_BASE}/memory/customers/${cid}?dealership_id=apex-kerala-01`
      );
      if (!res.ok) return;
      const json = await res.json();
      setConsentActive(Boolean(json.data?.consent_active));
      setPreferences(json.data?.preferences || []);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    const savedCid =
      typeof window !== "undefined" ? window.localStorage.getItem("awy_customer_id") : null;
    if (savedCid) {
      const timer = window.setTimeout(() => {
        setCustomerId(savedCid);
        void loadMemory(savedCid);
      }, 0);
      return () => window.clearTimeout(timer);
    }
  }, [loadMemory]);

  const handleLinkProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await fetch(`${API_V1_BASE}/memory/customers`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          dealership_id: "apex-kerala-01",
          name: name.trim(),
          phone: phone.trim() || null,
          email: email.trim() || null,
        }),
      });
      if (res.status === 409) {
        setErrorMsg("These contact details do not identify a single profile. Check your details or contact the dealership.");
        return;
      }
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const json = await res.json();
      const cid = json.data.id as string;
      setCustomerId(cid);
      if (typeof window !== "undefined") window.localStorage.setItem("awy_customer_id", cid);
      await loadMemory(cid);
      setStatusMsg("Customer profile linked. Manage consent and preferences below.");
    } catch {
      setErrorMsg("Unable to link customer profile.");
    }
  };

  const handleToggleConsent = async (granted: boolean) => {
    if (!customerId) return;
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await fetch(`${API_V1_BASE}/memory/consent`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          customer_id: customerId,
          dealership_id: "apex-kerala-01",
          purpose: "persistent_memory",
          granted,
        }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      await loadMemory(customerId);
      setStatusMsg(
        granted
          ? "Persistent preference consent granted."
          : "Consent withdrawn. Stored preferences will no longer be recalled."
      );
    } catch {
      setErrorMsg("Failed to update consent record.");
    }
  };

  const handleSavePreference = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!customerId) return;
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await fetch(
        `${API_V1_BASE}/memory/customers/${customerId}/preferences`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            dealership_id: "apex-kerala-01",
            key: prefKey,
            value: prefValue,
            source: "confirmed",
          }),
        }
      );
      const json = await res.json().catch(() => ({}));
      if (!res.ok) {
        setErrorMsg(json?.detail || "Consent is required before saving preferences.");
        return;
      }
      await loadMemory(customerId);
      setStatusMsg("Confirmed preference saved.");
    } catch {
      setErrorMsg("Failed to save preference.");
    }
  };

  const handleDeleteMemory = async () => {
    if (!customerId) return;
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await fetch(
        `${API_V1_BASE}/memory/customers/${customerId}?dealership_id=apex-kerala-01`,
        { method: "DELETE" }
      );
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      await loadMemory(customerId);
      setStatusMsg("Stored preferences and eligible conversation history deleted.");
    } catch {
      setErrorMsg("Failed to delete customer memory.");
    }
  };

  const handleExportData = async () => {
    if (!customerId) return;
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await fetch(
        `${API_V1_BASE}/memory/customers/${customerId}/export?dealership_id=apex-kerala-01`
      );
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const json = await res.json();
      const blob = new Blob([JSON.stringify(json.data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `awy-customer-export-${customerId.slice(0, 8)}.json`;
      link.click();
      URL.revokeObjectURL(url);
      setStatusMsg("Exported your profile, consents, preferences, leads, and appointments.");
    } catch {
      setErrorMsg("Failed to export customer data.");
    }
  };

  const handleUnlinkLocalProfile = () => {
    try {
      window.localStorage.removeItem("awy_customer_id");
    } catch {
      // ignore
    }
    setCustomerId(null);
    setPreferences([]);
    setConsentActive(false);
    setStatusMsg("Local profile unlinked from this browser.");
  };

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      <div className="flex flex-col justify-between gap-3 border-b border-slate-200 pb-5 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Preferences & Privacy Controls
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Control what AWY remembers across your automotive visits. You can edit, withdraw consent, or erase data anytime.
          </p>
        </div>
        <button
          type="button"
          onClick={onOpenVoiceSettings}
          className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          Voice & Audio Settings
        </button>
      </div>

      {statusMsg && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs text-emerald-800">
          {statusMsg}
        </div>
      )}
      {errorMsg && (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-xs text-red-700">
          {errorMsg}
        </div>
      )}

      {!customerId ? (
        <form
          onSubmit={handleLinkProfile}
          className="rounded-2xl border border-slate-200 bg-white p-6 text-xs space-y-4"
        >
          <h2 className="text-sm font-bold text-slate-900">Identify Profile to Manage Preferences</h2>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <input
              type="text"
              required
              placeholder="Your Name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="rounded-xl border border-slate-200 p-2.5 text-slate-800"
            />
            <input
              type="tel"
              placeholder="Phone Number"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className="rounded-xl border border-slate-200 p-2.5 text-slate-800"
            />
            <input
              type="email"
              placeholder="Email Address"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="rounded-xl border border-slate-200 p-2.5 text-slate-800"
            />
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="submit"
              className="rounded-xl bg-indigo-600 px-4 py-2 font-semibold text-white transition-smooth hover:bg-indigo-700"
            >
              Continue to Privacy Controls
            </button>
            <Link
              href="/login?next=/assistant?tab=settings"
              className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-2 font-semibold text-slate-700 transition-smooth hover:bg-slate-100"
            >
              Sign in with Google
            </Link>
          </div>
        </form>
      ) : (
        <div className="space-y-6">
          <div className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 sm:flex-row sm:items-center">
            <div>
              <h2 className="text-sm font-bold text-slate-900">Persistent Preference Memory</h2>
              <p className="mt-1 text-xs text-slate-500">
                Status:{" "}
                <strong className={consentActive ? "text-emerald-700" : "text-slate-700"}>
                  {consentActive ? "Consent Active" : "Consent Not Granted / Withdrawn"}
                </strong>
              </p>
            </div>
            <div className="flex flex-wrap gap-2 text-xs">
              {!consentActive ? (
                <button
                  type="button"
                  onClick={() => void handleToggleConsent(true)}
                  className="rounded-xl bg-indigo-600 px-4 py-2 font-semibold text-white hover:bg-indigo-700"
                >
                  Grant Memory Consent
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => void handleToggleConsent(false)}
                  className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-2 font-semibold text-amber-800 hover:bg-amber-100"
                >
                  Withdraw Consent
                </button>
              )}
              <button
                type="button"
                onClick={() => void handleExportData()}
                className="rounded-xl border border-slate-200 bg-white px-4 py-2 font-semibold text-slate-700 transition-smooth hover:bg-slate-50"
              >
                Export My Data
              </button>
              <button
                type="button"
                onClick={() => void handleDeleteMemory()}
                className="rounded-xl border border-red-200 bg-red-50 px-4 py-2 font-semibold text-red-700 hover:bg-red-100"
              >
                Delete Stored Memory
              </button>
              {!user && (
                <button
                  type="button"
                  onClick={handleUnlinkLocalProfile}
                  className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 font-medium text-slate-600 hover:bg-slate-100"
                >
                  Switch Profile
                </button>
              )}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4">
            <h2 className="text-sm font-bold text-slate-900">Saved Automotive Preferences</h2>
            {preferences.length === 0 ? (
              <p className="text-xs text-slate-400">
                {consentActive
                  ? "No preferences saved yet."
                  : "Grant consent above to view or save your vehicle preferences."}
              </p>
            ) : (
              <div className="divide-y divide-slate-100 text-xs">
                {preferences.map((p) => (
                  <div key={p.key} className="flex items-center justify-between py-2.5">
                    <div>
                      <span className="font-semibold text-slate-800">{p.key}</span>
                      <span className="ml-2 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-600">
                        {p.source}
                      </span>
                    </div>
                    <span className="font-mono text-slate-700">
                      {typeof p.value === "object" && p.value && "value" in p.value
                        ? String((p.value as { value: unknown }).value)
                        : JSON.stringify(p.value)}
                    </span>
                  </div>
                ))}
              </div>
            )}

            <form onSubmit={handleSavePreference} className="flex flex-wrap gap-2 border-t border-slate-100 pt-4 text-xs">
              <select
                value={prefKey}
                onChange={(e) => setPrefKey(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-slate-700"
              >
                <option value="budget_max_inr">Max Budget (INR)</option>
                <option value="preferred_fuel">Preferred Fuel Type</option>
                <option value="preferred_transmission">Preferred Transmission</option>
                <option value="preferred_body_type">Preferred Body Type</option>
              </select>
              <input
                type="text"
                value={prefValue}
                onChange={(e) => setPrefValue(e.target.value)}
                className="flex-1 rounded-xl border border-slate-200 px-3 py-2 text-slate-800"
                placeholder="Value"
              />
              <button
                type="submit"
                disabled={!consentActive}
                className="rounded-xl bg-slate-900 px-4 py-2 font-semibold text-white hover:bg-slate-800 disabled:opacity-40"
              >
                Save Preference
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
