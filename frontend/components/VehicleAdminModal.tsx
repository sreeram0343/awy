"use client";

import React, { useState } from "react";
import type { Vehicle } from "../lib/vehicle";
import { API_V1_BASE } from "../lib/api";

interface VehicleAdminModalProps {
  isOpen: boolean;
  onClose: () => void;
  vehicleToEdit: Vehicle | null;
  onSaveSuccess: (savedVehicle: Vehicle) => void;
  onDeleteSuccess: (id: string) => void;
}

const DEFAULT_FORM_DATA: Partial<Vehicle> = {
  make: "Tata",
  model: "",
  variant: "",
  category: "SUV",
  body_type: "SUV",
  fuel_type: "Petrol",
  transmission: "Manual",
  ex_showroom_price: 1200000,
  ncap_rating: 5,
  mileage_kpl: 18.0,
  ev_range_km: undefined,
  ground_clearance_mm: 200,
  boot_space_litres: 380,
  airbags_count: 6,
  warranty_years: 3,
  key_features: ["Touchscreen Infotainment", "Dual Airbags", "Rear Camera"],
  image_url: "/vehicles/tata_nexon.jpg",
};

export const VehicleAdminModal: React.FC<VehicleAdminModalProps> = (props) => {
  if (!props.isOpen) return null;
  const formKey = props.vehicleToEdit?.id ?? "new-vehicle";
  return <VehicleAdminModalInner key={formKey} {...props} />;
};

const VehicleAdminModalInner: React.FC<VehicleAdminModalProps> = ({
  onClose,
  vehicleToEdit,
  onSaveSuccess,
  onDeleteSuccess,
}) => {
  const [formData, setFormData] = useState<Partial<Vehicle>>(() =>
    vehicleToEdit ? { ...vehicleToEdit } : { ...DEFAULT_FORM_DATA }
  );

  const [featuresInput, setFeaturesInput] = useState(() =>
    vehicleToEdit
      ? (vehicleToEdit.key_features || []).join(", ")
      : "Touchscreen Infotainment, Dual Airbags, Rear Camera"
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formData.make || !formData.model) {
      setError("Please specify make and model");
      return;
    }

    setLoading(true);
    setError(null);

    const parsedFeatures = featuresInput
      .split(",")
      .map((f) => f.trim())
      .filter(Boolean);

    const payload = {
      ...formData,
      key_features: parsedFeatures,
    };

    try {
      const isEdit = Boolean(vehicleToEdit && vehicleToEdit.id);
      const url = isEdit
        ? `${API_V1_BASE}/vehicles/${vehicleToEdit!.id}`
        : `${API_V1_BASE}/vehicles`;
      const method = isEdit ? "PUT" : "POST";

      const token =
        typeof window !== "undefined" ? window.sessionStorage.getItem("awy_staff_token") : null;
      const headers: Record<string, string> = { "Content-Type": "application/json" };
      if (token) headers.Authorization = `Bearer ${token}`;

      const res = await fetch(url, {
        method,
        headers,
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        setError(errBody?.detail || `Failed to save vehicle (${res.status}). Sign in as manager in Staff CRM.`);
        return;
      }

      const json = await res.json();
      onSaveSuccess(json.data);
      onClose();
    } catch {
      setError("Unable to reach backend API to save vehicle.");
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async () => {
    if (!vehicleToEdit || !vehicleToEdit.id) return;
    if (!confirm(`Are you sure you want to delete ${vehicleToEdit.make} ${vehicleToEdit.model}?`)) return;

    setLoading(true);
    setError(null);
    try {
      const token =
        typeof window !== "undefined" ? window.sessionStorage.getItem("awy_staff_token") : null;
      const headers: Record<string, string> = {};
      if (token) headers.Authorization = `Bearer ${token}`;

      const res = await fetch(`${API_V1_BASE}/vehicles/${vehicleToEdit.id}`, {
        method: "DELETE",
        headers,
      });
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        setError(errBody?.detail || `Failed to delete vehicle (${res.status}). Manager sign-in required.`);
        return;
      }
      onDeleteSuccess(vehicleToEdit.id);
      onClose();
    } catch {
      setError("Unable to reach backend API to delete vehicle.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 overflow-y-auto">
      <div onClick={onClose} className="fixed inset-0 bg-slate-900/40 backdrop-blur-xs" />

      <div className="relative w-full max-w-xl rounded-3xl border border-slate-200 bg-white p-6 shadow-2xl z-10 max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <h3 className="text-base font-bold text-slate-900">
            {vehicleToEdit ? `Edit ${vehicleToEdit.make} ${vehicleToEdit.model}` : "Add New Vehicle to Catalog"}
          </h3>
          <button onClick={onClose} className="rounded-lg p-1 text-slate-400 hover:bg-slate-100">
            ✕
          </button>
        </div>

        {error && (
          <div className="mt-3 rounded-xl bg-red-50 p-2.5 text-xs text-red-600 font-medium">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-4 space-y-3.5 text-xs">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="font-semibold text-slate-700 block mb-1">Make / Brand</label>
              <select
                value={formData.make}
                onChange={(e) => setFormData({ ...formData, make: e.target.value })}
                className="w-full rounded-xl border border-slate-200 bg-white p-2 text-slate-800"
              >
                <option value="Tata">Tata</option>
                <option value="Hyundai">Hyundai</option>
                <option value="Mahindra">Mahindra</option>
                <option value="Maruti Suzuki">Maruti Suzuki</option>
                <option value="Kia">Kia</option>
                <option value="Toyota">Toyota</option>
              </select>
            </div>

            <div>
              <label className="font-semibold text-slate-700 block mb-1">Model Name</label>
              <input
                type="text"
                required
                value={formData.model || ""}
                onChange={(e) => setFormData({ ...formData, model: e.target.value })}
                placeholder="e.g. Nexon, Creta, Harrier"
                className="w-full rounded-xl border border-slate-200 p-2 text-slate-800"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="font-semibold text-slate-700 block mb-1">Variant Name</label>
              <input
                type="text"
                value={formData.variant || ""}
                onChange={(e) => setFormData({ ...formData, variant: e.target.value })}
                placeholder="e.g. Fearless Plus S"
                className="w-full rounded-xl border border-slate-200 p-2 text-slate-800"
              />
            </div>

            <div>
              <label className="font-semibold text-slate-700 block mb-1">Ex-Showroom Price (INR)</label>
              <input
                type="number"
                required
                value={formData.ex_showroom_price || ""}
                onChange={(e) => setFormData({ ...formData, ex_showroom_price: parseFloat(e.target.value) })}
                placeholder="e.g. 1349000"
                className="w-full rounded-xl border border-slate-200 p-2 text-slate-800 font-mono"
              />
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="font-semibold text-slate-700 block mb-1">Fuel Type</label>
              <select
                value={formData.fuel_type}
                onChange={(e) => setFormData({ ...formData, fuel_type: e.target.value })}
                className="w-full rounded-xl border border-slate-200 bg-white p-2 text-slate-800"
              >
                <option value="Petrol">Petrol</option>
                <option value="Diesel">Diesel</option>
                <option value="Electric">Electric</option>
                <option value="Hybrid">Hybrid</option>
                <option value="CNG">CNG</option>
              </select>
            </div>

            <div>
              <label className="font-semibold text-slate-700 block mb-1">Transmission</label>
              <input
                type="text"
                value={formData.transmission || ""}
                onChange={(e) => setFormData({ ...formData, transmission: e.target.value })}
                placeholder="e.g. 7-Speed DCA"
                className="w-full rounded-xl border border-slate-200 p-2 text-slate-800"
              />
            </div>

            <div>
              <label className="font-semibold text-slate-700 block mb-1">NCAP Rating (1-5★)</label>
              <select
                value={formData.ncap_rating}
                onChange={(e) => setFormData({ ...formData, ncap_rating: parseInt(e.target.value) })}
                className="w-full rounded-xl border border-slate-200 bg-white p-2 text-slate-800"
              >
                <option value={5}>5 Stars (Highest)</option>
                <option value={4}>4 Stars</option>
                <option value={3}>3 Stars</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="font-semibold text-slate-700 block mb-1">
                {formData.fuel_type === "Electric" ? "EV Range (km)" : "Mileage (km/l)"}
              </label>
              <input
                type="number"
                step="0.1"
                value={
                  formData.fuel_type === "Electric"
                    ? formData.ev_range_km || ""
                    : formData.mileage_kpl || ""
                }
                onChange={(e) => {
                  const val = parseFloat(e.target.value);
                  if (formData.fuel_type === "Electric") {
                    setFormData({ ...formData, ev_range_km: val });
                  } else {
                    setFormData({ ...formData, mileage_kpl: val });
                  }
                }}
                placeholder="e.g. 17.5"
                className="w-full rounded-xl border border-slate-200 p-2 text-slate-800 font-mono"
              />
            </div>

            <div>
              <label className="font-semibold text-slate-700 block mb-1">Ground Clearance (mm)</label>
              <input
                type="number"
                value={formData.ground_clearance_mm || 200}
                onChange={(e) => setFormData({ ...formData, ground_clearance_mm: parseInt(e.target.value) })}
                placeholder="208"
                className="w-full rounded-xl border border-slate-200 p-2 text-slate-800 font-mono"
              />
            </div>
          </div>

          <div>
            <label className="font-semibold text-slate-700 block mb-1">Key Features (comma-separated)</label>
            <textarea
              rows={2}
              value={featuresInput}
              onChange={(e) => setFeaturesInput(e.target.value)}
              placeholder="e.g. 360 Degree Camera, Ventilated Seats, Sunroof, ADAS"
              className="w-full rounded-xl border border-slate-200 p-2 text-slate-800"
            />
          </div>

          <div>
            <label className="font-semibold text-slate-700 block mb-1">Image URL</label>
            <input
              type="text"
              value={formData.image_url || ""}
              onChange={(e) => setFormData({ ...formData, image_url: e.target.value })}
              placeholder="/vehicles/tata_nexon.jpg"
              className="w-full rounded-xl border border-slate-200 p-2 text-slate-800 font-mono text-[11px]"
            />
          </div>

          {/* Action Buttons */}
          <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-3">
            {vehicleToEdit ? (
              <button
                type="button"
                onClick={handleDelete}
                className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs font-semibold text-red-600 hover:bg-red-100 transition"
              >
                Delete Vehicle
              </button>
            ) : <div />}

            <div className="flex space-x-2">
              <button
                type="button"
                onClick={onClose}
                className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={loading}
                className="rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-blue-700 disabled:opacity-50"
              >
                {loading ? "Saving..." : vehicleToEdit ? "Update Vehicle" : "Create Vehicle"}
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
};
