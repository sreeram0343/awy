"use client";

import React, { useState } from "react";
import Image from "next/image";
import { Vehicle } from "./VehicleCard";
import { CompareIcon, CheckIcon, VoiceIcon } from "./AwyIcons";

interface VehicleComparisonViewProps {
  vehicles: Vehicle[];
  allVehicles: Vehicle[];
  onRemoveVehicle: (id: string) => void;
  onAddVehicle: (vehicle: Vehicle) => void;
  language: "en" | "ml";
  onOpenTestDrive?: (vehicle: Vehicle) => void;
  onOpenEMI?: (vehicle: Vehicle) => void;
  onAskAI?: (prompt: string) => void;
  onOpenDetails?: (vehicle: Vehicle) => void;
}

export const VehicleComparisonView: React.FC<VehicleComparisonViewProps> = ({
  vehicles,
  allVehicles,
  onRemoveVehicle,
  onAddVehicle,
  language,
  onOpenTestDrive,
  onOpenEMI,
  onAskAI,
  onOpenDetails,
}) => {
  const [selectedToAdd, setSelectedToAdd] = useState<string>("");

  const formatINR = (amt: number) => {
    const lakhs = amt / 100000;
    return `₹${lakhs.toFixed(2)} Lakh`;
  };

  const availableToAdd = allVehicles.filter(
    (av) => !vehicles.some((v) => v.id === av.id)
  );

  const handleAdd = () => {
    if (!selectedToAdd) return;
    const found = allVehicles.find((v) => v.id === selectedToAdd);
    if (found) {
      onAddVehicle(found);
      setSelectedToAdd("");
    }
  };

  // Difference detection helpers
  const minPrice = Math.min(...vehicles.map((v) => v.ex_showroom_price));
  const maxSafety = Math.max(...vehicles.map((v) => v.ncap_rating || 0));

  const handleAskAIComparison = () => {
    if (!onAskAI || vehicles.length < 2) return;
    const names = vehicles.map((v) => `${v.make} ${v.model}`).join(" vs ");
    onAskAI(`Compare ${names} side by side. Highlight differences in performance, safety ratings, fuel economy or EV range, and tell me which one is better value for family use.`);
  };

  if (vehicles.length === 0) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-16 text-center">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-50 text-blue-600">
          <CompareIcon className="h-7 w-7" />
        </div>
        <h2 className="mt-4 text-lg font-bold text-slate-900">No Vehicles Selected for Comparison</h2>
        <p className="mt-1 text-xs text-slate-500 max-w-md mx-auto">
          Add 2 or 3 vehicles from the Vehicle Catalog to compare their verified technical specifications, mileage, pricing, and safety ratings side by side.
        </p>
        {allVehicles.length > 0 && (
          <div className="mt-6 flex justify-center space-x-2">
            <button
              onClick={() => onAddVehicle(allVehicles[0])}
              className="rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-blue-700"
            >
              Add {allVehicles[0].make} {allVehicles[0].model}
            </button>
            {allVehicles[1] && (
              <button
                onClick={() => onAddVehicle(allVehicles[1])}
                className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Add {allVehicles[1].make} {allVehicles[1].model}
              </button>
            )}
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between border-b border-slate-200/80 pb-5 gap-4">
        <div>
          <div className="flex items-center space-x-2">
            <h1 className="text-xl font-bold tracking-tight text-slate-900 sm:text-2xl">
              Side-by-Side Vehicle Comparison
            </h1>
            <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-semibold text-blue-700">
              {vehicles.length}/3 Selected
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Compare verified specifications, pricing, Kerala road taxes, and safety differences.
          </p>
        </div>

        {/* AI Compare Analysis Button */}
        <div className="flex items-center space-x-2">
          {vehicles.length >= 2 && onAskAI && (
            <button
              onClick={handleAskAIComparison}
              className="flex items-center space-x-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:from-blue-700 hover:to-indigo-700 transition"
            >
              <VoiceIcon className="h-4 w-4" />
              <span>Ask AWY AI Comparison</span>
            </button>
          )}

          {vehicles.length < 3 && availableToAdd.length > 0 && (
            <div className="flex items-center space-x-1">
              <select
                value={selectedToAdd}
                onChange={(e) => setSelectedToAdd(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-700 focus:border-blue-500"
              >
                <option value="">+ Add vehicle to compare</option>
                {availableToAdd.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.make} {v.model} ({v.variant})
                  </option>
                ))}
              </select>
              <button
                onClick={handleAdd}
                disabled={!selectedToAdd}
                className="rounded-xl bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-40"
              >
                Add
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Comparison Grid */}
      <div className="mt-6 overflow-x-auto">
        <div className="min-w-[640px]">
          {/* Vehicle Headers Row */}
          <div className="grid grid-cols-4 gap-4 border-b border-slate-200 pb-6">
            <div className="flex flex-col justify-end">
              <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">
                Specifications
              </span>
            </div>

            {vehicles.map((v) => (
              <div key={v.id} className="relative flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs">
                <button
                  onClick={() => onRemoveVehicle(v.id)}
                  className="absolute top-2 right-2 flex h-6 w-6 items-center justify-center rounded-full bg-slate-100 text-slate-400 hover:bg-red-50 hover:text-red-600 text-xs"
                  title="Remove from comparison"
                >
                  ✕
                </button>

                <div className="relative h-28 w-full overflow-hidden rounded-xl bg-slate-50 mb-3">
                  <Image
                    src={v.image_url || "/vehicles/tata_nexon.jpg"}
                    alt={v.model}
                    fill
                    className="object-cover"
                  />
                </div>

                <div>
                  <span className="text-[10px] font-bold text-blue-600 uppercase">{v.make}</span>
                  <h3 className="text-sm font-bold text-slate-900 leading-tight">{v.model}</h3>
                  <p className="text-[11px] text-slate-500">{v.variant}</p>
                  <p className="mt-1 text-base font-extrabold font-mono text-slate-900">
                    {formatINR(v.ex_showroom_price)}
                  </p>
                </div>

                <div className="mt-3 flex space-x-1.5">
                  <button
                    onClick={() => onOpenTestDrive && onOpenTestDrive(v)}
                    className="flex-1 rounded-lg bg-blue-600 py-1.5 text-[11px] font-semibold text-white shadow-2xs hover:bg-blue-700"
                  >
                    Test Drive
                  </button>
                  <button
                    onClick={() => onOpenDetails && onOpenDetails(v)}
                    className="rounded-lg border border-slate-200 px-2 py-1.5 text-[11px] font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    Details
                  </button>
                </div>
              </div>
            ))}
          </div>

          {/* Comparison Rows */}
          <div className="divide-y divide-slate-100 text-xs">
            {/* Ex-showroom Price */}
            <div className="grid grid-cols-4 py-3 items-center">
              <span className="font-semibold text-slate-500">Ex-Showroom Price</span>
              {vehicles.map((v) => (
                <div key={v.id} className="font-mono font-bold text-slate-900">
                  <span className={v.ex_showroom_price === minPrice ? "text-emerald-600 font-extrabold" : ""}>
                    {formatINR(v.ex_showroom_price)}
                  </span>
                  {v.ex_showroom_price === minPrice && (
                    <span className="ml-1 text-[10px] text-emerald-600 font-semibold">(Lowest Price)</span>
                  )}
                </div>
              ))}
            </div>

            {/* Fuel Type & Transmission */}
            <div className="grid grid-cols-4 py-3 items-center">
              <span className="font-semibold text-slate-500">Fuel & Transmission</span>
              {vehicles.map((v) => (
                <div key={v.id} className="text-slate-800">
                  <span className="font-semibold">{v.fuel_type}</span> • {v.transmission}
                </div>
              ))}
            </div>

            {/* Mileage / EV Range */}
            <div className="grid grid-cols-4 py-3 items-center">
              <span className="font-semibold text-slate-500">Mileage / EV Range</span>
              {vehicles.map((v) => (
                <div key={v.id} className="font-semibold text-slate-800">
                  {v.ev_range_km ? (
                    <span className="text-blue-600">{v.ev_range_km} km (Zero Emission)</span>
                  ) : (
                    <span className="text-emerald-600">{v.mileage_kpl} km/l ARAI</span>
                  )}
                </div>
              ))}
            </div>

            {/* Safety Rating */}
            <div className="grid grid-cols-4 py-3 items-center">
              <span className="font-semibold text-slate-500">GNCAP Safety Rating</span>
              {vehicles.map((v) => (
                <div key={v.id} className="flex items-center space-x-1 font-bold text-slate-900">
                  <span className={v.ncap_rating === maxSafety ? "text-emerald-600 font-extrabold" : ""}>
                    {v.ncap_rating}★
                  </span>
                  {v.ncap_rating === 5 && (
                    <span className="rounded bg-emerald-50 text-emerald-700 px-1 text-[10px]">5-Star Safest</span>
                  )}
                </div>
              ))}
            </div>

            {/* Airbags Count */}
            <div className="grid grid-cols-4 py-3 items-center">
              <span className="font-semibold text-slate-500">Airbags</span>
              {vehicles.map((v) => (
                <div key={v.id} className="text-slate-800 font-medium">
                  {v.airbags_count || 6} Airbags Standard
                </div>
              ))}
            </div>

            {/* Ground Clearance */}
            <div className="grid grid-cols-4 py-3 items-center">
              <span className="font-semibold text-slate-500">Ground Clearance</span>
              {vehicles.map((v) => (
                <div key={v.id} className="text-slate-800 font-mono">
                  {v.ground_clearance_mm || 200} mm
                </div>
              ))}
            </div>

            {/* Boot Space */}
            <div className="grid grid-cols-4 py-3 items-center">
              <span className="font-semibold text-slate-500">Boot Capacity</span>
              {vehicles.map((v) => (
                <div key={v.id} className="text-slate-800 font-mono">
                  {v.boot_space_litres || 382} Litres
                </div>
              ))}
            </div>

            {/* Warranty */}
            <div className="grid grid-cols-4 py-3 items-center">
              <span className="font-semibold text-slate-500">Warranty Coverage</span>
              {vehicles.map((v) => (
                <div key={v.id} className="text-slate-800">
                  {v.warranty_years || 3} Years
                </div>
              ))}
            </div>

            {/* Key Features */}
            <div className="grid grid-cols-4 py-4 items-start">
              <span className="font-semibold text-slate-500">Standout Features</span>
              {vehicles.map((v) => (
                <div key={v.id} className="space-y-1 text-[11px] text-slate-700">
                  {(v.key_features || []).slice(0, 4).map((feat, i) => (
                    <div key={i} className="flex items-center space-x-1.5">
                      <span className="text-emerald-500 font-bold">✓</span>
                      <span>{feat}</span>
                    </div>
                  ))}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
