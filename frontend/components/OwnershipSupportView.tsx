"use client";

import React, { useCallback, useEffect, useState } from "react";
import { API_V1_BASE } from "../lib/api";
import { useAuth } from "./AuthProvider";

interface ServiceMilestone {
  km: number;
  months: number;
  label: string;
  tasks: string[];
}

interface ServiceScheduleInfo {
  vehicle_label: string;
  odometer_km: number;
  segment: string;
  next_service_due_km: number;
  next_service_due_date: string;
  remaining_km: number;
  is_overdue: boolean;
  guidance: string;
  milestones: ServiceMilestone[];
  recall_notice: string;
  verified_source: string;
}

interface WarrantyInfo {
  vehicle_label: string;
  warranty_expiry_date?: string | null;
  warranty_km_limit: number;
  standard_warranty_years: number;
  hv_battery_warranty_years?: number | null;
  hv_battery_warranty_km?: number | null;
  coverage: string[];
  exclusions: string[];
  verified_source: string;
}

interface ServiceAppointmentItem {
  id: string;
  vehicle_label: string;
  service_type: string;
  preferred_date: string;
  preferred_time_slot: string;
  status: string;
  notes?: string;
}

interface ComplaintItem {
  id: string;
  title: string;
  category: string;
  severity: string;
  status: string;
  resolution_summary?: string;
  escalated_to_manager: boolean;
  created_at: string;
}

export const OwnershipSupportView: React.FC = () => {
  const { user } = useAuth();
  const [customerId, setCustomerId] = useState<string | null>(null);
  const [category, setCategory] = useState<"4W" | "2W">("4W");
  const [fuelType, setFuelType] = useState("Petrol");
  const [odometerKm, setOdometerKm] = useState("9500");

  const [schedule, setSchedule] = useState<ServiceScheduleInfo | null>(null);
  const [warranty, setWarranty] = useState<WarrantyInfo | null>(null);
  const [serviceAppointments, setServiceAppointments] = useState<ServiceAppointmentItem[]>([]);
  const [complaints, setComplaints] = useState<ComplaintItem[]>([]);

  // Service booking form
  const [srvName, setSrvName] = useState(user?.name || "");
  const [srvPhone, setSrvPhone] = useState("");
  const [srvVehicle, setSrvVehicle] = useState("Tata Nexon");
  const [srvType, setSrvType] = useState<"routine_service" | "warranty_claim" | "repair" | "diagnostic">("routine_service");
  const [srvDate, setSrvDate] = useState(() => new Date(Date.now() + 86400_000).toISOString().slice(0, 10));
  const [srvSlot, setSrvSlot] = useState("09:30 AM");
  const [srvIssue, setSrvIssue] = useState("");
  const [srvConsent, setSrvConsent] = useState(false);

  // Complaint form
  const [compName, setCompName] = useState(user?.name || "");
  const [compPhone, setCompPhone] = useState("");
  const [compVehicle, setCompVehicle] = useState("Tata Nexon");
  const [compCategory, setCompCategory] = useState<
    "service_quality" | "warranty_dispute" | "billing" | "delivery_delay" | "vehicle_defect"
  >("service_quality");
  const [compSeverity, setCompSeverity] = useState<"low" | "medium" | "high" | "critical">("medium");
  const [compTitle, setCompTitle] = useState("");
  const [compDesc, setCompDesc] = useState("");

  const [noticeMsg, setNoticeMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadGuidanceAndHistory = useCallback(
    async (cid: string | null, cat: string, fuel: string, odo: string) => {
      try {
        const params = new URLSearchParams({
          category: cat,
          fuel_type: fuel,
          odometer_km: String(Number(odo) || 0),
          dealership_id: "apex-kerala-01",
        });
        if (cid) params.set("customer_id", cid);

        const [schedRes, warRes] = await Promise.all([
          fetch(`${API_V1_BASE}/ownership/service-schedule?${params.toString()}`),
          fetch(`${API_V1_BASE}/ownership/warranty?${params.toString()}`),
        ]);
        if (schedRes.ok) {
          const sj = await schedRes.json();
          setSchedule(sj.data);
        }
        if (warRes.ok) {
          const wj = await warRes.json();
          setWarranty(wj.data);
        }

        if (cid) {
          const [saRes, compRes] = await Promise.all([
            fetch(`${API_V1_BASE}/ownership/service-appointments/customer?customer_id=${encodeURIComponent(cid)}`),
            fetch(`${API_V1_BASE}/complaints/customer?customer_id=${encodeURIComponent(cid)}`),
          ]);
          if (saRes.ok) {
            const saj = await saRes.json();
            setServiceAppointments(Array.isArray(saj.data) ? saj.data : []);
          }
          if (compRes.ok) {
            const cj = await compRes.json();
            setComplaints(Array.isArray(cj.data) ? cj.data : []);
          }
        }
      } catch {
        setErrorMsg("Unable to load maintenance and warranty information right now.");
      }
    },
    []
  );

  useEffect(() => {
    const timer = window.setTimeout(() => {
      const cid = window.localStorage.getItem("awy_customer_id");
      setCustomerId(cid);
      void loadGuidanceAndHistory(cid, "4W", "Petrol", "9500");
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadGuidanceAndHistory]);

  const handleServiceRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!srvConsent) {
      setErrorMsg("Consent is required before sending your service request to dealership staff.");
      return;
    }
    setErrorMsg(null);
    setNoticeMsg(null);
    try {
      const res = await fetch(`${API_V1_BASE}/ownership/service-appointments/request`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          customer_id: customerId,
          customer_name: srvName.trim(),
          customer_phone: srvPhone.trim(),
          vehicle_label: srvVehicle.trim(),
          service_type: srvType,
          preferred_date: srvDate,
          preferred_time_slot: srvSlot,
          reported_issue: srvIssue.trim() || null,
          odometer_km: Number(odometerKm) || null,
          consent_given: true,
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `HTTP ${res.status}`);
      }
      const json = await res.json();
      setServiceAppointments((prev) => [json.data, ...prev]);
      setNoticeMsg(
        `Service appointment requested (status: ${json.data.status}). A dealership service advisor will confirm your slot.`
      );
      setSrvIssue("");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to submit service request.");
    }
  };

  const handleComplaintSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setNoticeMsg(null);
    try {
      const res = await fetch(`${API_V1_BASE}/complaints`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          customer_id: customerId,
          customer_name: compName.trim(),
          customer_phone: compPhone.trim(),
          vehicle_label: compVehicle.trim() || null,
          category: compCategory,
          severity: compSeverity,
          title: compTitle.trim(),
          description: compDesc.trim(),
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `HTTP ${res.status}`);
      }
      const json = await res.json();
      setComplaints((prev) => [json.data, ...prev]);
      setNoticeMsg(
        `Complaint #${String(json.data.id).slice(0, 8)} logged (status: ${json.data.status}) and queued for authorized dealership resolution.`
      );
      setCompTitle("");
      setCompDesc("");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to submit complaint.");
    }
  };

  return (
    <div className="space-y-6 pb-8">
      <div className="border-b border-slate-200 pb-4">
        <h2 className="text-xl font-semibold text-slate-900">Ownership Support &amp; Resolution</h2>
        <p className="text-sm text-slate-500">
          Verified maintenance intervals, warranty terms, workshop service requests, and customer complaint resolution.
        </p>
      </div>

      {noticeMsg && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs text-emerald-800">
          {noticeMsg}
        </div>
      )}
      {errorMsg && (
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-700">
          {errorMsg}
        </div>
      )}

      {/* Maintenance & Warranty Guidance */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-base font-semibold text-slate-900">
            Maintenance Schedule &amp; Warranty Coverage
          </h3>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value === "2W" ? "2W" : "4W")}
              className="rounded-lg border border-slate-200 px-2.5 py-1.5"
            >
              <option value="4W">Car (4W)</option>
              <option value="2W">Motorcycle (2W)</option>
            </select>
            <select
              value={fuelType}
              onChange={(e) => setFuelType(e.target.value)}
              className="rounded-lg border border-slate-200 px-2.5 py-1.5"
            >
              <option value="Petrol">Petrol / Diesel</option>
              <option value="EV">Electric (EV)</option>
            </select>
            <input
              type="number"
              value={odometerKm}
              onChange={(e) => setOdometerKm(e.target.value)}
              className="w-28 rounded-lg border border-slate-200 px-2.5 py-1.5"
              placeholder="Odometer km"
            />
            <button
              type="button"
              onClick={() => void loadGuidanceAndHistory(customerId, category, fuelType, odometerKm)}
              className="rounded-lg bg-slate-900 px-3 py-1.5 font-medium text-white hover:bg-slate-800"
            >
              Refresh Guidance
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {schedule && (
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-2 text-xs">
              <p className="font-semibold text-slate-900">
                {schedule.vehicle_label} — Next Due: {schedule.next_service_due_km.toLocaleString()} km (
                {schedule.next_service_due_date})
              </p>
              <p className="text-slate-600">{schedule.guidance}</p>
              <ul className="space-y-1.5 pt-1">
                {schedule.milestones.map((m) => (
                  <li key={m.label} className="rounded-lg bg-white p-2.5 border border-slate-200">
                    <span className="font-semibold text-slate-800">{m.label}:</span>{" "}
                    <span className="text-slate-600">{m.tasks.join(", ")}</span>
                  </li>
                ))}
              </ul>
              <p className="text-[11px] text-amber-800">{schedule.recall_notice}</p>
              <p className="text-[11px] text-slate-500">Source: {schedule.verified_source}</p>
            </div>
          )}

          {warranty && (
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-2 text-xs">
              <p className="font-semibold text-slate-900">
                Warranty Terms ({warranty.standard_warranty_years} yrs /{" "}
                {warranty.warranty_km_limit.toLocaleString()} km)
              </p>
              {warranty.hv_battery_warranty_years && (
                <p className="font-medium text-indigo-700">
                  EV HV Battery Coverage: {warranty.hv_battery_warranty_years} yrs /{" "}
                  {(warranty.hv_battery_warranty_km || 160000).toLocaleString()} km
                </p>
              )}
              <div>
                <p className="font-semibold text-slate-800">Covered:</p>
                <ul className="list-disc pl-4 text-slate-600 space-y-0.5">
                  {warranty.coverage.map((c) => (
                    <li key={c}>{c}</li>
                  ))}
                </ul>
              </div>
              <div>
                <p className="font-semibold text-slate-800">Standard Exclusions:</p>
                <ul className="list-disc pl-4 text-slate-600 space-y-0.5">
                  {warranty.exclusions.map((ex) => (
                    <li key={ex}>{ex}</li>
                  ))}
                </ul>
              </div>
              <p className="text-[11px] text-slate-500">Source: {warranty.verified_source}</p>
            </div>
          )}
        </div>
      </div>

      {/* Service Request & Complaint Forms */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <form
          onSubmit={handleServiceRequest}
          className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3"
        >
          <h3 className="text-base font-semibold text-slate-900">Request Service Appointment</h3>
          <div className="grid grid-cols-2 gap-2.5">
            <input
              type="text"
              value={srvName}
              onChange={(e) => setSrvName(e.target.value)}
              required
              placeholder="Your name"
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            />
            <input
              type="tel"
              value={srvPhone}
              onChange={(e) => setSrvPhone(e.target.value)}
              required
              placeholder="Phone number"
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            />
          </div>
          <div className="grid grid-cols-2 gap-2.5">
            <input
              type="text"
              value={srvVehicle}
              onChange={(e) => setSrvVehicle(e.target.value)}
              required
              placeholder="Vehicle model"
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            />
            <select
              value={srvType}
              onChange={(e) =>
                setSrvType(
                  e.target.value as "routine_service" | "warranty_claim" | "repair" | "diagnostic"
                )
              }
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            >
              <option value="routine_service">Routine Periodic Service</option>
              <option value="warranty_claim">Warranty Inspection</option>
              <option value="diagnostic">Noise / Diagnostic Check</option>
              <option value="repair">Repair Work</option>
            </select>
          </div>
          <div className="grid grid-cols-2 gap-2.5">
            <input
              type="date"
              value={srvDate}
              onChange={(e) => setSrvDate(e.target.value)}
              required
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            />
            <select
              value={srvSlot}
              onChange={(e) => setSrvSlot(e.target.value)}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            >
              <option value="09:30 AM">09:30 AM</option>
              <option value="11:30 AM">11:30 AM</option>
              <option value="02:30 PM">02:30 PM</option>
            </select>
          </div>
          <textarea
            value={srvIssue}
            onChange={(e) => setSrvIssue(e.target.value)}
            rows={2}
            placeholder="Describe service needs or symptoms (if brake/airbag safety issue, stop driving & alert staff)"
            className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
          />
          <label className="flex items-center gap-2 text-xs text-slate-600">
            <input
              type="checkbox"
              checked={srvConsent}
              onChange={(e) => setSrvConsent(e.target.checked)}
            />
            I consent to share my contact details with the authorized dealership service advisor.
          </label>
          <button
            type="submit"
            className="w-full rounded-xl bg-slate-900 py-2.5 text-xs font-semibold text-white hover:bg-slate-800"
          >
            Submit Service Request
          </button>

          {serviceAppointments.length > 0 && (
            <div className="pt-3 border-t border-slate-100 space-y-2">
              <p className="text-xs font-semibold text-slate-700">Your Service Requests</p>
              {serviceAppointments.map((sa) => (
                <div
                  key={sa.id}
                  className="flex items-center justify-between rounded-xl bg-slate-50 px-3 py-2 text-xs"
                >
                  <span>
                    {sa.vehicle_label} • {sa.preferred_date} ({sa.preferred_time_slot})
                  </span>
                  <span className="rounded-full bg-white px-2 py-0.5 font-medium text-slate-700">
                    {sa.status}
                  </span>
                </div>
              ))}
            </div>
          )}
        </form>

        <form
          onSubmit={handleComplaintSubmit}
          className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3"
        >
          <h3 className="text-base font-semibold text-slate-900">Report &amp; Track a Complaint</h3>
          <div className="grid grid-cols-2 gap-2.5">
            <input
              type="text"
              value={compName}
              onChange={(e) => setCompName(e.target.value)}
              required
              placeholder="Your name"
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            />
            <input
              type="tel"
              value={compPhone}
              onChange={(e) => setCompPhone(e.target.value)}
              required
              placeholder="Phone number"
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            />
          </div>
          <div className="grid grid-cols-3 gap-2">
            <input
              type="text"
              value={compVehicle}
              onChange={(e) => setCompVehicle(e.target.value)}
              placeholder="Vehicle"
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            />
            <select
              value={compCategory}
              onChange={(e) =>
                setCompCategory(
                  e.target.value as
                    | "service_quality"
                    | "warranty_dispute"
                    | "billing"
                    | "delivery_delay"
                    | "vehicle_defect"
                )
              }
              className="rounded-xl border border-slate-200 px-2 py-2 text-xs"
            >
              <option value="service_quality">Service Quality</option>
              <option value="warranty_dispute">Warranty Dispute</option>
              <option value="billing">Billing Issue</option>
              <option value="delivery_delay">Delivery Delay</option>
              <option value="vehicle_defect">Vehicle Defect</option>
            </select>
            <select
              value={compSeverity}
              onChange={(e) =>
                setCompSeverity(e.target.value as "low" | "medium" | "high" | "critical")
              }
              className="rounded-xl border border-slate-200 px-2 py-2 text-xs"
            >
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="critical">Critical</option>
            </select>
          </div>
          <input
            type="text"
            value={compTitle}
            onChange={(e) => setCompTitle(e.target.value)}
            required
            placeholder="Brief complaint summary"
            className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
          />
          <textarea
            value={compDesc}
            onChange={(e) => setCompDesc(e.target.value)}
            required
            rows={3}
            placeholder="Explain what happened at the dealership or service center..."
            className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
          />
          <button
            type="submit"
            className="w-full rounded-xl bg-rose-700 py-2.5 text-xs font-semibold text-white hover:bg-rose-800"
          >
            Submit Complaint for Escalation
          </button>

          {complaints.length > 0 && (
            <div className="pt-3 border-t border-slate-100 space-y-2">
              <p className="text-xs font-semibold text-slate-700">Your Logged Complaints</p>
              {complaints.map((c) => (
                <div key={c.id} className="rounded-xl bg-slate-50 p-3 text-xs space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900">{c.title}</span>
                    <span className="rounded-full bg-white px-2 py-0.5 font-medium text-slate-700">
                      {c.status}
                    </span>
                  </div>
                  {c.resolution_summary && (
                    <p className="text-emerald-800">Resolution: {c.resolution_summary}</p>
                  )}
                </div>
              ))}
            </div>
          )}
        </form>
      </div>
    </div>
  );
};
