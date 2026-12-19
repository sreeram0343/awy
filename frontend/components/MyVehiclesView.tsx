"use client";

import React, { useCallback, useEffect, useState } from "react";
import { API_V1_BASE } from "../lib/api";
import { useAuth } from "./AuthProvider";

export interface OwnedVehicleRecord {
  id: string;
  customer_id: string;
  make: string;
  model: string;
  variant: string;
  category: "4W" | "2W";
  fuel_type: string;
  registration_number?: string;
  purchase_date?: string;
  odometer_km: number;
  last_service_date?: string;
  last_service_km?: number;
  next_service_due_km: number;
  next_service_due_date?: string;
  warranty_expiry_date?: string;
  warranty_km_limit: number;
  extended_warranty_years: number;
}

interface MyVehiclesViewProps {
  language: "en" | "ml";
  onAskAI: (prompt: string) => void;
  onOpenOwnershipSupport: () => void;
}

export const MyVehiclesView: React.FC<MyVehiclesViewProps> = ({
  language,
  onAskAI,
  onOpenOwnershipSupport,
}) => {
  const { user } = useAuth();
  const [customerId, setCustomerId] = useState<string | null>(null);
  const [customerName, setCustomerName] = useState(user?.name || "");
  const [customerPhone, setCustomerPhone] = useState("");
  const [customerEmail, setCustomerEmail] = useState(user?.email || "");

  const [ownedVehicles, setOwnedVehicles] = useState<OwnedVehicleRecord[]>([]);
  const [make, setMake] = useState("Tata");
  const [model, setModel] = useState("Nexon");
  const [variant, setVariant] = useState("Fearless Plus S");
  const [category, setCategory] = useState<"4W" | "2W">("4W");
  const [fuelType, setFuelType] = useState("Petrol");
  const [regNo, setRegNo] = useState("");
  const [purchaseDate, setPurchaseDate] = useState("2026-06-01");
  const [odometerKm, setOdometerKm] = useState("9600");

  const [odometerUpdates, setOdometerUpdates] = useState<Record<string, string>>({});
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadOwned = useCallback(async (cid: string) => {
    try {
      const res = await fetch(
        `${API_V1_BASE}/ownership/vehicles?customer_id=${encodeURIComponent(cid)}&dealership_id=apex-kerala-01`
      );
      if (!res.ok) return;
      const json = await res.json();
      setOwnedVehicles(Array.isArray(json.data) ? json.data : []);
    } catch {
      setErrorMsg("Unable to load your vehicle records.");
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      const cid = window.localStorage.getItem("awy_customer_id");
      if (cid) {
        setCustomerId(cid);
        void loadOwned(cid);
      }
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadOwned]);

  const handleLinkCustomer = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await fetch(`${API_V1_BASE}/memory/customers`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          dealership_id: "apex-kerala-01",
          name: customerName.trim(),
          phone: customerPhone.trim() || null,
          email: customerEmail.trim() || null,
          preferred_language: language,
        }),
      });
      if (res.status === 409) {
        setErrorMsg("These contact details do not identify a single profile. Check your details or contact the dealership.");
        return;
      }
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const json = await res.json();
      const cid = json.data.id as string;
      window.localStorage.setItem("awy_customer_id", cid);
      setCustomerId(cid);
      setStatusMsg("Customer profile linked for post-purchase tracking.");
      await loadOwned(cid);
    } catch {
      setErrorMsg("Unable to verify or create customer profile.");
    }
  };

  const handleRegisterVehicle = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!customerId) return;
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await fetch(`${API_V1_BASE}/ownership/vehicles`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          customer_id: customerId,
          dealership_id: "apex-kerala-01",
          make: make.trim(),
          model: model.trim(),
          variant: variant.trim() || "Standard",
          category,
          fuel_type: fuelType,
          registration_number: regNo.trim() || null,
          purchase_date: purchaseDate || null,
          odometer_km: Number(odometerKm) || 0,
        }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setStatusMsg("Vehicle added to My Vehicles with maintenance schedule & warranty tracking.");
      await loadOwned(customerId);
    } catch {
      setErrorMsg("Could not add vehicle. Check field values and backend availability.");
    }
  };

  const handleUpdateOdometer = async (vehicleId: string) => {
    if (!customerId) return;
    const raw = odometerUpdates[vehicleId];
    if (!raw || Number.isNaN(Number(raw))) return;
    setErrorMsg(null);
    try {
      const res = await fetch(`${API_V1_BASE}/ownership/vehicles/${vehicleId}/odometer`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          dealership_id: "apex-kerala-01",
          odometer_km: Number(raw),
        }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setStatusMsg("Odometer and next service due estimate updated.");
      await loadOwned(customerId);
    } catch {
      setErrorMsg("Unable to update odometer.");
    }
  };

  return (
    <div className="space-y-6 pb-8">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-4">
        <div>
          <h2 className="text-xl font-semibold text-slate-900">My Vehicles</h2>
          <p className="text-sm text-slate-500">
            Track your owned cars and motorcycles, upcoming service intervals, and warranty validity.
          </p>
        </div>
        <button
          type="button"
          onClick={onOpenOwnershipSupport}
          className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
        >
          Open Ownership Support
        </button>
      </div>

      {statusMsg && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs text-emerald-800">
          {statusMsg}
        </div>
      )}
      {errorMsg && (
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-700">
          {errorMsg}
        </div>
      )}

      {!customerId ? (
        <form
          onSubmit={handleLinkCustomer}
          className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4 max-w-xl"
        >
          <h3 className="text-base font-semibold text-slate-900">
            Link Your Ownership Profile
          </h3>
          <p className="text-xs text-slate-500">
            Enter your name and phone number to view or register vehicles owned through AWY.
          </p>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <input
              type="text"
              value={customerName}
              onChange={(e) => setCustomerName(e.target.value)}
              required
              placeholder="Full name"
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs outline-none focus:border-indigo-500"
            />
            <input
              type="tel"
              value={customerPhone}
              onChange={(e) => setCustomerPhone(e.target.value)}
              required
              placeholder="Mobile number (+91...)"
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs outline-none focus:border-indigo-500"
            />
          </div>
          <input
            type="email"
            value={customerEmail}
            onChange={(e) => setEmailOrFallback(e.target.value, setCustomerEmail)}
            placeholder="Email (optional)"
            className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs outline-none focus:border-indigo-500"
          />
          <button
            type="submit"
            className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
          >
            Link Ownership Profile
          </button>
        </form>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-7">
            {ownedVehicles.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-8 text-center text-xs text-slate-500">
                No owned vehicles registered under your profile yet. Add your car or motorcycle on the right.
              </div>
            ) : (
              ownedVehicles.map((ov) => (
                <div key={ov.id} className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="text-base font-semibold text-slate-900">
                        {ov.make} {ov.model}{" "}
                        <span className="text-xs font-normal text-slate-500">{ov.variant}</span>
                      </p>
                      <p className="text-xs text-slate-500">
                        {ov.category} • {ov.fuel_type}
                        {ov.registration_number ? ` • Reg: ${ov.registration_number}` : ""}
                      </p>
                    </div>
                    <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-700">
                      {ov.odometer_km.toLocaleString()} km
                    </span>
                  </div>

                  <div className="grid grid-cols-1 gap-2 rounded-xl bg-slate-50 p-3 text-xs sm:grid-cols-2">
                    <div>
                      <span className="text-slate-500">Next Service Due:</span>{" "}
                      <span className="font-semibold text-slate-900">
                        {ov.next_service_due_km.toLocaleString()} km
                      </span>
                      {ov.next_service_due_date ? ` (${ov.next_service_due_date})` : ""}
                    </div>
                    <div>
                      <span className="text-slate-500">Warranty Valid Until:</span>{" "}
                      <span className="font-semibold text-slate-900">
                        {ov.warranty_expiry_date || "OEM Standard"} /{" "}
                        {ov.warranty_km_limit.toLocaleString()} km
                      </span>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    <input
                      type="number"
                      min={ov.odometer_km}
                      value={odometerUpdates[ov.id] ?? ""}
                      onChange={(e) =>
                        setOdometerUpdates((prev) => ({ ...prev, [ov.id]: e.target.value }))
                      }
                      placeholder="New odometer km"
                      className="w-40 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs outline-none focus:border-indigo-500"
                    />
                    <button
                      type="button"
                      onClick={() => void handleUpdateOdometer(ov.id)}
                      className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      Update Odometer
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        onAskAI(`When is my next service due for ${ov.make} ${ov.model}?`)
                      }
                      className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
                    >
                      Ask AWY Service Advice
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>

          <form
            onSubmit={handleRegisterVehicle}
            className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3 lg:col-span-5 h-fit"
          >
            <h3 className="text-base font-semibold text-slate-900">Add Owned Vehicle</h3>
            <div className="grid grid-cols-2 gap-2.5">
              <input
                type="text"
                value={make}
                onChange={(e) => setMake(e.target.value)}
                required
                placeholder="Make (e.g., Tata)"
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs outline-none focus:border-indigo-500"
              />
              <input
                type="text"
                value={model}
                onChange={(e) => setModel(e.target.value)}
                required
                placeholder="Model (e.g., Nexon)"
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs outline-none focus:border-indigo-500"
              />
            </div>
            <input
              type="text"
              value={variant}
              onChange={(e) => setVariant(e.target.value)}
              placeholder="Variant"
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs outline-none focus:border-indigo-500"
            />
            <div className="grid grid-cols-2 gap-2.5">
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value === "2W" ? "2W" : "4W")}
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
              >
                <option value="4W">Car (4W)</option>
                <option value="2W">Motorcycle (2W)</option>
              </select>
              <select
                value={fuelType}
                onChange={(e) => setFuelType(e.target.value)}
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
              >
                <option value="Petrol">Petrol</option>
                <option value="Diesel">Diesel</option>
                <option value="EV">Electric (EV)</option>
                <option value="Hybrid">Hybrid</option>
              </select>
            </div>
            <div className="grid grid-cols-2 gap-2.5">
              <input
                type="text"
                value={regNo}
                onChange={(e) => setRegNo(e.target.value)}
                placeholder="Reg No (e.g., KL07...)"
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs outline-none focus:border-indigo-500"
              />
              <input
                type="number"
                value={odometerKm}
                onChange={(e) => setOdometerKm(e.target.value)}
                placeholder="Odometer km"
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs outline-none focus:border-indigo-500"
              />
            </div>
            <label className="block text-[11px] font-medium text-slate-600">
              Purchase Date
              <input
                type="date"
                value={purchaseDate}
                onChange={(e) => setPurchaseDate(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
            </label>
            <button
              type="submit"
              className="w-full rounded-xl bg-slate-900 py-2.5 text-xs font-semibold text-white hover:bg-slate-800"
            >
              Register Vehicle
            </button>
          </form>
        </div>
      )}
    </div>
  );
};

function setEmailOrFallback(val: string, setter: (v: string) => void) {
  setter(val);
}
