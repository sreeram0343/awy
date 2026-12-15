"use client";

import React, { useState } from "react";
import Image from "next/image";
import type { Vehicle } from "../lib/vehicle";
import { HeartIcon, CompareIcon, CheckIcon, VoiceIcon } from "./AwyIcons";

interface VehicleDetailsModalProps {
  vehicle: Vehicle | null;
  isOpen: boolean;
  onClose: () => void;
  language: "en" | "ml";
  isFavourite?: boolean;
  onToggleFavourite?: (vehicle: Vehicle) => void;
  onAddToCompare?: (vehicle: Vehicle) => void;
  onOpenTestDrive?: (vehicle: Vehicle) => void;
  onOpenEMI?: (vehicle: Vehicle) => void;
  onAskAI?: (prompt: string) => void;
  onEditVehicle?: (vehicle: Vehicle) => void;
}

export const VehicleDetailsModal: React.FC<VehicleDetailsModalProps> = ({
  vehicle,
  isOpen,
  onClose,
  language,
  isFavourite = false,
  onToggleFavourite,
  onAddToCompare,
  onOpenTestDrive,
  onOpenEMI,
  onAskAI,
  onEditVehicle,
}) => {
  const [activeTab, setActiveTab] = useState<
    "overview" | "specs" | "dimensions" | "safety" | "pricing"
  >("overview");
  const [selectedImageIndex, setSelectedImageIndex] = useState(0);

  if (!isOpen || !vehicle) return null;

  const formatINR = (amt: number) => {
    const lakhs = amt / 100000;
    return `₹${lakhs.toFixed(2)} Lakh`;
  };

  const estimatedOnRoad = vehicle.ex_showroom_price * 1.15 + 38000;

  // Image gallery with fallback
  const gallery = [
    vehicle.image_url || (vehicle.fuel_type === "Electric" ? "/vehicles/tata_nexon_ev.jpg" : vehicle.make === "Hyundai" ? "/vehicles/hyundai_creta.jpg" : "/vehicles/tata_nexon.jpg"),
    "/vehicles/tata_nexon.jpg",
    "/vehicles/hyundai_creta.jpg",
  ];

  const variants = [
    { name: vehicle.variant, price: vehicle.ex_showroom_price, transmission: vehicle.transmission, active: true },
    { name: "Creative Plus S", price: vehicle.ex_showroom_price * 0.92, transmission: "Manual", active: false },
    { name: "Pure Plus Sunroof", price: vehicle.ex_showroom_price * 0.84, transmission: "Manual", active: false },
    { name: "Smart Plus Opt", price: vehicle.ex_showroom_price * 0.74, transmission: "Manual", active: false },
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-6 overflow-y-auto">
      {/* Backdrop */}
      <div onClick={onClose} className="fixed inset-0 bg-slate-900/40 backdrop-blur-xs transition-opacity" />

      {/* Modal Container */}
      <div className="relative w-full max-w-4xl rounded-3xl border border-slate-200 bg-white shadow-2xl z-10 overflow-hidden my-auto max-h-[92vh] flex flex-col">
        {/* Sticky Header */}
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4 bg-white/95 backdrop-blur-xs shrink-0">
          <div className="flex items-center space-x-3">
            <span className="rounded-md border border-blue-200 bg-blue-50/70 px-2 py-0.5 text-xs font-bold text-blue-700">
              {vehicle.make}
            </span>
            <div>
              <h2 className="text-base font-bold text-slate-900 sm:text-lg leading-tight">
                {vehicle.make} {vehicle.model}
              </h2>
              <p className="text-xs text-slate-400">{vehicle.variant} • {vehicle.year || 2026} Edition</p>
            </div>
          </div>

          <div className="flex items-center space-x-2">
            {onToggleFavourite && (
              <button
                onClick={() => onToggleFavourite(vehicle)}
                className={`flex h-9 w-9 items-center justify-center rounded-xl border transition ${
                  isFavourite
                    ? "border-red-200 bg-red-50 text-red-500"
                    : "border-slate-200 text-slate-400 hover:text-red-500 hover:bg-slate-50"
                }`}
                title="Save to Favourites"
              >
                <HeartIcon className="h-4 w-4" filled={isFavourite} />
              </button>
            )}

            {onAddToCompare && (
              <button
                onClick={() => onAddToCompare(vehicle)}
                className="flex items-center space-x-1.5 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 transition"
              >
                <CompareIcon className="h-4 w-4 text-slate-500" />
                <span className="hidden sm:inline">Compare</span>
              </button>
            )}

            {onEditVehicle && (
              <button
                onClick={() => onEditVehicle(vehicle)}
                className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition"
              >
                Edit
              </button>
            )}

            <button
              onClick={onClose}
              className="flex h-9 w-9 items-center justify-center rounded-xl border border-slate-200 text-slate-400 hover:bg-slate-100 hover:text-slate-700 transition"
            >
              ✕
            </button>
          </div>
        </div>

        {/* Scrollable Content */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {/* Top Hero Section: Gallery & Quick Spec Badges */}
          <div className="grid grid-cols-1 md:grid-cols-12 gap-6">
            {/* Gallery Column */}
            <div className="md:col-span-7 flex flex-col space-y-3">
              <div className="relative h-64 sm:h-72 w-full overflow-hidden rounded-2xl bg-slate-100 border border-slate-200/80">
                <Image
                  src={gallery[selectedImageIndex]}
                  alt={`${vehicle.make} ${vehicle.model}`}
                  fill
                  className="object-cover transition-all duration-300"
                  priority
                />

                {/* Badges Overlay */}
                <div className="absolute top-3 left-3 flex flex-wrap gap-1.5">
                  <span className="rounded-full bg-slate-900/80 px-2.5 py-0.5 text-[11px] font-semibold text-white backdrop-blur-xs">
                    {vehicle.fuel_type}
                  </span>
                  {vehicle.ncap_rating && (
                    <span className="rounded-full bg-emerald-600/90 px-2.5 py-0.5 text-[11px] font-semibold text-white backdrop-blur-xs">
                      {vehicle.ncap_rating}★ GNCAP Safety
                    </span>
                  )}
                  <span className="rounded-full bg-blue-600/90 px-2.5 py-0.5 text-[11px] font-semibold text-white backdrop-blur-xs">
                    In Stock
                  </span>
                </div>
              </div>

              {/* Thumbnails row */}
              <div className="flex items-center space-x-2">
                {gallery.map((img, idx) => (
                  <button
                    key={idx}
                    onClick={() => setSelectedImageIndex(idx)}
                    className={`relative h-14 w-20 overflow-hidden rounded-xl border-2 transition ${
                      selectedImageIndex === idx ? "border-blue-600 ring-2 ring-blue-100" : "border-slate-200 opacity-70 hover:opacity-100"
                    }`}
                  >
                    <Image src={img} alt="Thumb" fill className="object-cover" />
                  </button>
                ))}
              </div>
            </div>

            {/* Quick Price & Purchase Box */}
            <div className="md:col-span-5 flex flex-col justify-between rounded-2xl border border-slate-200 bg-slate-50/50 p-5">
              <div>
                <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  Ex-Showroom Price
                </span>
                <div className="mt-1 flex items-baseline space-x-2">
                  <span className="text-2xl sm:text-3xl font-extrabold text-slate-900 font-mono tracking-tight">
                    {formatINR(vehicle.ex_showroom_price)}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  Est. On-Road Kerala: <strong className="text-slate-800">{formatINR(estimatedOnRoad)}</strong>
                </p>

                {/* Key Spec Summary Pills */}
                <div className="mt-4 grid grid-cols-2 gap-2 text-xs">
                  <div className="rounded-xl border border-slate-200 bg-white p-2.5">
                    <span className="text-[10px] text-slate-400 block font-medium">Transmission</span>
                    <span className="font-semibold text-slate-800">{vehicle.transmission}</span>
                  </div>
                  <div className="rounded-xl border border-slate-200 bg-white p-2.5">
                    <span className="text-[10px] text-slate-400 block font-medium">
                      {vehicle.ev_range_km ? "EV Range (ARAI)" : "Fuel Mileage"}
                    </span>
                    <span className="font-semibold text-slate-800">
                      {vehicle.ev_range_km ? `${vehicle.ev_range_km} km` : `${vehicle.mileage_kpl} kpl`}
                    </span>
                  </div>
                  <div className="rounded-xl border border-slate-200 bg-white p-2.5">
                    <span className="text-[10px] text-slate-400 block font-medium">Seating Capacity</span>
                    <span className="font-semibold text-slate-800">{vehicle.seating_capacity || 5} Seater</span>
                  </div>
                  <div className="rounded-xl border border-slate-200 bg-white p-2.5">
                    <span className="text-[10px] text-slate-400 block font-medium">Warranty</span>
                    <span className="font-semibold text-slate-800">{vehicle.warranty_years || 3} Years / Unlimited km</span>
                  </div>
                </div>
              </div>

              {/* Action Buttons */}
              <div className="mt-5 space-y-2">
                <button
                  onClick={() => onOpenTestDrive && onOpenTestDrive(vehicle)}
                  className="w-full rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 py-3 text-xs font-bold text-white shadow-md hover:from-blue-700 hover:to-indigo-700 transition active:scale-98"
                >
                  Book Priority Test Drive
                </button>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    onClick={() => onOpenEMI && onOpenEMI(vehicle)}
                    className="rounded-xl border border-slate-200 bg-white py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition"
                  >
                    {language === "ml" ? "EMI കണക്കാക്കുക" : "Calculate EMI"}
                  </button>
                  <button
                    onClick={() => onAskAI && onAskAI(`Tell me all about ${vehicle.make} ${vehicle.model} specifications, safety ratings, and how it compares to rivals.`)}
                    className="flex items-center justify-center space-x-1.5 rounded-xl border border-blue-200 bg-blue-50/70 py-2 text-xs font-semibold text-blue-700 hover:bg-blue-100/70 transition"
                  >
                    <VoiceIcon className="h-3.5 w-3.5" />
                    <span>Ask AWY AI</span>
                  </button>
                </div>
              </div>
            </div>
          </div>

          {/* Navigation Detail Tabs */}
          <div className="border-b border-slate-200">
            <div className="flex space-x-4">
              {[
                { id: "overview", label: "Overview & Features" },
                { id: "specs", label: "Engine & Performance" },
                { id: "dimensions", label: "Dimensions & Capacity" },
                { id: "safety", label: "Safety & Ratings" },
                { id: "pricing", label: "Variants & Pricing" },
              ].map((tab) => (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id as "overview" | "specs" | "dimensions" | "safety" | "pricing")}
                  className={`border-b-2 py-2.5 text-xs font-semibold transition ${
                    activeTab === tab.id
                      ? "border-blue-600 text-blue-600"
                      : "border-transparent text-slate-500 hover:text-slate-800"
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          </div>

          {/* Tab 1: Overview & Features */}
          {activeTab === "overview" && (
            <div className="space-y-4">
              <h4 className="text-xs font-bold text-slate-900 uppercase tracking-wider">
                Key Standard & Premium Features
              </h4>
              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2.5">
                {(vehicle.key_features || [
                  "Touchscreen Infotainment System",
                  "Wireless Smartphone Connectivity",
                  "Automatic Climate Control",
                  "Rear Parking Camera with Guidelines",
                  "ISOFIX Child Seat Mounts",
                  "Electric ORVM with Turn Indicators"
                ]).map((feat, idx) => (
                  <div key={idx} className="flex items-center space-x-2 rounded-xl border border-slate-200 bg-white p-3 text-xs text-slate-700">
                    <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-md bg-emerald-50 text-emerald-600">
                      <CheckIcon className="h-3.5 w-3.5" />
                    </span>
                    <span className="font-medium">{feat}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Tab 2: Specs */}
          {activeTab === "specs" && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
              <div className="rounded-2xl border border-slate-200 bg-white p-4 space-y-2.5">
                <h5 className="font-bold text-slate-900 border-b pb-1.5">Powertrain & Transmission</h5>
                <div className="flex justify-between text-slate-600">
                  <span>Fuel Type</span>
                  <span className="font-semibold text-slate-800">{vehicle.fuel_type}</span>
                </div>
                <div className="flex justify-between text-slate-600">
                  <span>Transmission</span>
                  <span className="font-semibold text-slate-800">{vehicle.transmission}</span>
                </div>
                {vehicle.engine_capacity_cc && (
                  <div className="flex justify-between text-slate-600">
                    <span>Engine Displacement</span>
                    <span className="font-semibold text-slate-800">{vehicle.engine_capacity_cc} cc</span>
                  </div>
                )}
                {vehicle.battery_capacity_kwh && (
                  <div className="flex justify-between text-slate-600">
                    <span>Battery Pack Capacity</span>
                    <span className="font-semibold text-slate-800">{vehicle.battery_capacity_kwh} kWh Lithium-Ion</span>
                  </div>
                )}
              </div>

              <div className="rounded-2xl border border-slate-200 bg-white p-4 space-y-2.5">
                <h5 className="font-bold text-slate-900 border-b pb-1.5">Efficiency & Range</h5>
                {vehicle.ev_range_km ? (
                  <>
                    <div className="flex justify-between text-slate-600">
                      <span>ARAI Certified EV Range</span>
                      <span className="font-semibold text-blue-600">{vehicle.ev_range_km} km</span>
                    </div>
                    <div className="flex justify-between text-slate-600">
                      <span>DC Fast Charging (10-80%)</span>
                      <span className="font-semibold text-slate-800">56 minutes</span>
                    </div>
                  </>
                ) : (
                  <div className="flex justify-between text-slate-600">
                    <span>ARAI Certified Mileage</span>
                    <span className="font-semibold text-emerald-600">{vehicle.mileage_kpl} km/l</span>
                  </div>
                )}
                <div className="flex justify-between text-slate-600">
                  <span>Emission Norms</span>
                  <span className="font-semibold text-slate-800">BS6 Phase 2 / RDE Compliant</span>
                </div>
              </div>
            </div>
          )}

          {/* Tab 3: Dimensions */}
          {activeTab === "dimensions" && (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="rounded-2xl border border-slate-200 bg-white p-3.5 text-center">
                <span className="text-[11px] text-slate-400 font-medium block">Ground Clearance</span>
                <span className="text-base font-bold text-slate-800 mt-1 block">
                  {vehicle.ground_clearance_mm || 200} mm
                </span>
                <span className="text-[10px] text-emerald-600 font-medium">Ideal for Indian terrain</span>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-white p-3.5 text-center">
                <span className="text-[11px] text-slate-400 font-medium block">Boot Space</span>
                <span className="text-base font-bold text-slate-800 mt-1 block">
                  {vehicle.boot_space_litres || 382} Litres
                </span>
                <span className="text-[10px] text-slate-400">Expandable 60:40</span>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-white p-3.5 text-center">
                <span className="text-[11px] text-slate-400 font-medium block">Seating</span>
                <span className="text-base font-bold text-slate-800 mt-1 block">
                  {vehicle.seating_capacity || 5} Persons
                </span>
                <span className="text-[10px] text-slate-400">2 + 3 configuration</span>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-white p-3.5 text-center">
                <span className="text-[11px] text-slate-400 font-medium block">Body Category</span>
                <span className="text-base font-bold text-slate-800 mt-1 block">
                  {vehicle.category}
                </span>
                <span className="text-[10px] text-slate-400">{vehicle.body_type || "Monocoque SUV"}</span>
              </div>
            </div>
          )}

          {/* Tab 4: Safety */}
          {activeTab === "safety" && (
            <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4 text-xs">
              <div className="flex items-center space-x-3">
                <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600 font-black text-xl">
                  {vehicle.ncap_rating || 5}★
                </span>
                <div>
                  <h5 className="font-bold text-slate-900 text-sm">Global NCAP Adult & Child Safety Score</h5>
                  <p className="text-slate-500">Rigid reinforced high-strength steel monocoque chassis structure</p>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-2">
                <div className="rounded-xl bg-slate-50 p-3">
                  <span className="font-semibold text-slate-800 block">Airbags</span>
                  <span className="text-slate-500">{vehicle.airbags_count || 6} Airbags Standard across all variants</span>
                </div>
                <div className="rounded-xl bg-slate-50 p-3">
                  <span className="font-semibold text-slate-800 block">Braking & Traction</span>
                  <span className="text-slate-500">ABS with EBD, Electronic Stability Program (ESP)</span>
                </div>
                <div className="rounded-xl bg-slate-50 p-3">
                  <span className="font-semibold text-slate-800 block">Child Safety</span>
                  <span className="text-slate-500">ISOFIX Anchors, Speed-sensing Auto Door Locks</span>
                </div>
              </div>
            </div>
          )}

          {/* Tab 5: Pricing & Variants */}
          {activeTab === "pricing" && (
            <div className="space-y-3 text-xs">
              <h5 className="font-bold text-slate-900">Available Variant Lineup</h5>
              <div className="space-y-2">
                {variants.map((v, i) => (
                  <div
                    key={i}
                    className={`flex items-center justify-between rounded-xl border p-3.5 ${
                      v.active ? "border-blue-500 bg-blue-50/40 font-semibold" : "border-slate-200 bg-white"
                    }`}
                  >
                    <div>
                      <span className="text-slate-900">{v.name}</span>
                      <span className="ml-2 text-[10px] text-slate-400">{v.transmission}</span>
                    </div>
                    <span className="font-mono font-bold text-slate-900">{formatINR(v.price)}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
