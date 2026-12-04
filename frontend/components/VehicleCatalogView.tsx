"use client";

import React, { useState, useEffect } from "react";
import Image from "next/image";
import { Vehicle } from "./VehicleCard";
import { SearchIcon, HeartIcon, CompareIcon, PlusIcon } from "./AwyIcons";
import { API_V1_BASE } from "../lib/api";

interface VehicleCatalogViewProps {
  language: "en" | "ml";
  onSelectVehicleForDetails: (vehicle: Vehicle) => void;
  onSelectVehicleForEMI: (vehicle: Vehicle) => void;
  onSelectVehicleForTestDrive: (vehicle: Vehicle) => void;
  onOpenCompareView: () => void;
  comparingVehicles: Vehicle[];
  onToggleCompare: (vehicle: Vehicle) => void;
  onOpenAddVehicleModal?: () => void;
  favourites: string[];
  onToggleFavourite: (vehicle: Vehicle) => void;
}

export const VehicleCatalogView: React.FC<VehicleCatalogViewProps> = ({
  language,
  onSelectVehicleForDetails,
  onSelectVehicleForEMI,
  onSelectVehicleForTestDrive,
  onOpenCompareView,
  comparingVehicles,
  onToggleCompare,
  onOpenAddVehicleModal,
  favourites,
  onToggleFavourite,
}) => {
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedMake, setSelectedMake] = useState<string>("All");
  const [selectedFuel, setSelectedFuel] = useState<string>("All");
  const [selectedCategory, setSelectedCategory] = useState<string>("All");
  const [maxPrice, setMaxPrice] = useState<number>(3000000);
  const [minNcap, setMinNcap] = useState<number>(0);
  const [showFavouritesOnly, setShowFavouritesOnly] = useState(false);
  const [sortBy, setSortBy] = useState<"featured" | "price_asc" | "price_desc" | "mileage" | "safety">("featured");

  const formatINR = (amt: number) => {
    const lakhs = amt / 100000;
    return `₹${lakhs.toFixed(2)} Lakh`;
  };

  // Fetch verified vehicles from backend with debounce
  useEffect(() => {
    const fetchVehicles = async () => {
      setLoading(true);
      try {
        const params = new URLSearchParams();
        if (searchQuery.trim()) params.append("query", searchQuery.trim());
        if (selectedMake !== "All") params.append("make", selectedMake);
        if (selectedFuel !== "All") params.append("fuel_type", selectedFuel);
        if (selectedCategory !== "All") params.append("category", selectedCategory);
        if (maxPrice < 3000000) params.append("max_price", maxPrice.toString());
        if (minNcap > 0) params.append("min_ncap", minNcap.toString());

        const url = `${API_V1_BASE}/vehicles?${params.toString()}`;
        const res = await fetch(url);
        if (res.ok) {
          const json = await res.json();
          if (json.data && Array.isArray(json.data)) {
            setVehicles(json.data);
            setLoading(false);
            return;
          }
        }
      } catch {
        // Fallback to local verified inventory
      }

      // Hardcoded fallback verified dataset with 6 vehicles
      setVehicles([
        {
          id: "11111111-1111-1111-1111-111111111111",
          make: "Tata",
          model: "Nexon",
          variant: "Fearless Plus S",
          category: "SUV",
          body_type: "SUV",
          fuel_type: "Petrol",
          transmission: "7-Speed DCA",
          ex_showroom_price: 1349000.0,
          ncap_rating: 5,
          mileage_kpl: 17.44,
          seating_capacity: 5,
          ground_clearance_mm: 208,
          boot_space_litres: 382,
          airbags_count: 6,
          warranty_years: 3,
          key_features: ["360 Degree Camera", "Ventilated Front Seats", "Voice Sunroof", "Wireless CarPlay", "Air Purifier"],
          image_url: "/vehicles/tata_nexon.jpg",
        },
        {
          id: "22222222-2222-2222-2222-222222222222",
          make: "Hyundai",
          model: "Creta",
          variant: "SX (O) 1.5 Turbo",
          category: "SUV",
          body_type: "SUV",
          fuel_type: "Petrol",
          transmission: "7-Speed DCT",
          ex_showroom_price: 1999000.0,
          ncap_rating: 4,
          mileage_kpl: 18.4,
          seating_capacity: 5,
          ground_clearance_mm: 190,
          boot_space_litres: 433,
          airbags_count: 6,
          warranty_years: 3,
          key_features: ["Level 2 ADAS (19 Features)", "Dual-zone Climate Control", "Bose 8-Speaker Audio", "Panoramic Sunroof"],
          image_url: "/vehicles/hyundai_creta.jpg",
        },
        {
          id: "33333333-3333-3333-3333-333333333333",
          make: "Tata",
          model: "Nexon EV",
          variant: "Empowered Plus Long Range",
          category: "SUV",
          body_type: "Electric SUV",
          fuel_type: "Electric",
          transmission: "Single-Speed Automatic",
          ex_showroom_price: 1699000.0,
          ev_range_km: 465.0,
          ncap_rating: 5,
          seating_capacity: 5,
          ground_clearance_mm: 190,
          boot_space_litres: 350,
          airbags_count: 6,
          warranty_years: 8,
          key_features: ["V2V & V2L Charging", "12.3-inch Cinematic Touchscreen", "Paddle Shifters Multi-Regen", "Fast DC Charging"],
          image_url: "/vehicles/tata_nexon_ev.jpg",
        },
        {
          id: "44444444-4444-4444-4444-444444444444",
          make: "Mahindra",
          model: "XUV700",
          variant: "AX7 L AWD",
          category: "SUV",
          body_type: "7-Seater SUV",
          fuel_type: "Diesel",
          transmission: "6-Speed Automatic",
          ex_showroom_price: 2399000.0,
          ncap_rating: 5,
          mileage_kpl: 16.57,
          seating_capacity: 7,
          ground_clearance_mm: 200,
          boot_space_litres: 450,
          airbags_count: 7,
          warranty_years: 3,
          key_features: ["Sony 3D 12-Speaker Sound", "Smart Door Handles", "Personalized Safety Alerts", "Dual HD Super-screens"],
          image_url: "/vehicles/tata_nexon.jpg",
        },
        {
          id: "55555555-5555-5555-5555-555555555555",
          make: "Maruti Suzuki",
          model: "Grand Vitara",
          variant: "Alpha Plus Strong Hybrid",
          category: "SUV",
          body_type: "Hybrid SUV",
          fuel_type: "Hybrid",
          transmission: "e-CVT",
          ex_showroom_price: 1993000.0,
          ncap_rating: 4,
          mileage_kpl: 27.97,
          seating_capacity: 5,
          ground_clearance_mm: 210,
          boot_space_litres: 373,
          airbags_count: 6,
          warranty_years: 3,
          key_features: ["Strong Hybrid Self-charging", "Head-Up Display (HUD)", "Panoramic Sunroof", "EV Only Drive Mode"],
          image_url: "/vehicles/hyundai_creta.jpg",
        },
        {
          id: "66666666-6666-6666-6666-666666666666",
          make: "Tata",
          model: "Punch",
          variant: "Creative Flagship DT",
          category: "Compact SUV",
          body_type: "Compact SUV",
          fuel_type: "Petrol",
          transmission: "5-Speed AMT",
          ex_showroom_price: 980000.0,
          ncap_rating: 5,
          mileage_kpl: 18.82,
          seating_capacity: 5,
          ground_clearance_mm: 187,
          boot_space_litres: 366,
          airbags_count: 2,
          warranty_years: 3,
          key_features: ["90-degree Door Opening", "5-Star Global NCAP", "Traction Pro Mode", "Harman Infotainment"],
          image_url: "/vehicles/tata_nexon.jpg",
        },
      ]);
      setLoading(false);
    };

    const timer = setTimeout(fetchVehicles, 150);
    return () => clearTimeout(timer);
  }, [searchQuery, selectedMake, selectedFuel, selectedCategory, maxPrice, minNcap]);

  // Client-side filtering & sorting
  const filteredVehicles = vehicles
    .filter((v) => {
      if (showFavouritesOnly && !favourites.includes(v.id)) return false;
      return true;
    })
    .sort((a, b) => {
      if (sortBy === "price_asc") return a.ex_showroom_price - b.ex_showroom_price;
      if (sortBy === "price_desc") return b.ex_showroom_price - a.ex_showroom_price;
      if (sortBy === "safety") return (b.ncap_rating || 0) - (a.ncap_rating || 0);
      if (sortBy === "mileage") {
        const effA = a.ev_range_km || a.mileage_kpl || 0;
        const effB = b.ev_range_km || b.mileage_kpl || 0;
        return effB - effA;
      }
      return 0;
    });

  const clearFilters = () => {
    setSearchQuery("");
    setSelectedMake("All");
    setSelectedFuel("All");
    setSelectedCategory("All");
    setMaxPrice(3000000);
    setMinNcap(0);
    setShowFavouritesOnly(false);
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      {/* Header Row */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between border-b border-slate-200/80 pb-5 gap-4">
        <div>
          <div className="flex items-center space-x-2">
            <h1 className="text-xl font-bold tracking-tight text-slate-900 sm:text-2xl">
              {language === "ml" ? "വാഹന കാറ്റലോഗ് & ഇൻവെന്ററി" : "Verified Vehicle Catalog"}
            </h1>
            <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-semibold text-blue-700">
              {filteredVehicles.length} Models Available
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Explore verified technical specifications, ex-showroom pricing, safety ratings, and test drive slots.
          </p>
        </div>

        {/* Admin Controls & Compare Button */}
        <div className="flex items-center space-x-2.5">
          {comparingVehicles.length > 0 && (
            <button
              onClick={onOpenCompareView}
              className="flex items-center space-x-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-blue-700 transition"
            >
              <CompareIcon className="h-4 w-4" />
              <span>Compare ({comparingVehicles.length})</span>
            </button>
          )}

          {onOpenAddVehicleModal && (
            <button
              onClick={onOpenAddVehicleModal}
              className="flex items-center space-x-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition shadow-2xs"
            >
              <PlusIcon className="h-4 w-4 text-blue-600" />
              <span>Add Vehicle</span>
            </button>
          )}
        </div>
      </div>

      {/* Search & Filter Toolbar */}
      <div className="mt-6 flex flex-col space-y-3 rounded-2xl border border-slate-200/80 bg-white p-4 shadow-xs">
        {/* Top Search Input + Sort */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="relative flex-1">
            <SearchIcon className="absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search by make (Tata, Hyundai), model (Nexon, Creta), or feature..."
              className="w-full rounded-xl border border-slate-200 bg-slate-50/50 pl-10 pr-4 py-2 text-xs text-slate-800 placeholder-slate-400 focus:border-blue-500 focus:bg-white focus:outline-hidden"
            />
          </div>

          <div className="flex items-center space-x-2">
            <span className="text-xs text-slate-400 font-medium whitespace-nowrap">Sort by:</span>
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as "featured" | "price_asc" | "price_desc" | "mileage" | "safety")}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-700 focus:border-blue-500 shadow-2xs"
            >
              <option value="featured">Featured Inventory</option>
              <option value="price_asc">Price: Low to High</option>
              <option value="price_desc">Price: High to Low</option>
              <option value="safety">GNCAP Safety: High to Low</option>
              <option value="mileage">Mileage / EV Range</option>
            </select>
          </div>
        </div>

        {/* Quick Filter Pills Row */}
        <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-100 text-xs">
          {/* Brand Filter */}
          <span className="font-semibold text-slate-500">Brand:</span>
          {["All", "Tata", "Hyundai", "Mahindra", "Maruti Suzuki"].map((m) => (
            <button
              key={m}
              onClick={() => setSelectedMake(m)}
              className={`rounded-lg px-2.5 py-1 font-medium transition ${
                selectedMake === m
                  ? "bg-blue-600 text-white font-semibold"
                  : "bg-slate-100 text-slate-600 hover:bg-slate-200"
              }`}
            >
              {m}
            </button>
          ))}

          <span className="mx-1 text-slate-200">|</span>

          {/* Fuel Filter */}
          <span className="font-semibold text-slate-500">Fuel:</span>
          {["All", "Petrol", "Electric", "Hybrid", "Diesel"].map((f) => (
            <button
              key={f}
              onClick={() => setSelectedFuel(f)}
              className={`rounded-lg px-2.5 py-1 font-medium transition ${
                selectedFuel === f
                  ? "bg-blue-600 text-white font-semibold"
                  : "bg-slate-100 text-slate-600 hover:bg-slate-200"
              }`}
            >
              {f}
            </button>
          ))}

          <span className="mx-1 text-slate-200">|</span>

          {/* Favourites Only */}
          <button
            onClick={() => setShowFavouritesOnly(!showFavouritesOnly)}
            className={`flex items-center space-x-1.5 rounded-lg px-2.5 py-1 font-medium transition ${
              showFavouritesOnly
                ? "bg-red-50 text-red-600 border border-red-200 font-semibold"
                : "bg-slate-100 text-slate-600 hover:bg-slate-200"
            }`}
          >
            <HeartIcon className="h-3.5 w-3.5 text-red-500" filled={showFavouritesOnly} />
            <span>Favourites ({favourites.length})</span>
          </button>

          {(searchQuery || selectedMake !== "All" || selectedFuel !== "All" || showFavouritesOnly) && (
            <button
              onClick={clearFilters}
              className="ml-auto text-[11px] font-semibold text-blue-600 hover:underline"
            >
              Reset Filters
            </button>
          )}
        </div>
      </div>

      {/* Vehicles Grid */}
      <div className="mt-6">
        {loading ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {[1, 2, 3, 4, 5, 6].map((i) => (
              <div key={i} className="h-96 rounded-3xl border border-slate-200 bg-white p-5 animate-pulse space-y-4">
                <div className="h-44 rounded-2xl bg-slate-100" />
                <div className="h-5 w-3/4 rounded bg-slate-100" />
                <div className="h-4 w-1/2 rounded bg-slate-100" />
              </div>
            ))}
          </div>
        ) : filteredVehicles.length === 0 ? (
          <div className="rounded-3xl border border-slate-200 bg-white p-16 text-center">
            <p className="text-base font-bold text-slate-800">No vehicles match your filter criteria.</p>
            <p className="mt-1 text-xs text-slate-400">Try adjusting your brand, fuel type, or search keywords.</p>
            <button
              onClick={clearFilters}
              className="mt-4 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-blue-700"
            >
              View All Inventory
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {filteredVehicles.map((vehicle) => {
              const isFav = favourites.includes(vehicle.id);
              const isComparing = comparingVehicles.some((v) => v.id === vehicle.id);

              return (
                <div
                  key={vehicle.id}
                  className="group relative flex flex-col justify-between rounded-3xl border border-slate-200/90 bg-white p-5 shadow-xs transition-all duration-200 hover:border-blue-300 hover:shadow-md"
                >
                  {/* Top Image & Overlays */}
                  <div>
                    <div className="relative h-48 w-full overflow-hidden rounded-2xl bg-slate-100">
                      <Image
                        src={vehicle.image_url || "/vehicles/tata_nexon.jpg"}
                        alt={`${vehicle.make} ${vehicle.model}`}
                        fill
                        className="object-cover group-hover:scale-103 transition-transform duration-300"
                      />

                      {/* Top Badges */}
                      <div className="absolute top-2.5 left-2.5 flex flex-wrap gap-1">
                        <span className="rounded-full bg-slate-900/80 px-2 py-0.5 text-[10px] font-semibold text-white backdrop-blur-xs">
                          {vehicle.fuel_type}
                        </span>
                        {vehicle.ncap_rating && (
                          <span className="rounded-full bg-emerald-600/90 px-2 py-0.5 text-[10px] font-semibold text-white backdrop-blur-xs">
                            {vehicle.ncap_rating}★ NCAP
                          </span>
                        )}
                      </div>

                      {/* Favourite Button */}
                      <button
                        onClick={() => onToggleFavourite(vehicle)}
                        className={`absolute top-2.5 right-2.5 flex h-7 w-7 items-center justify-center rounded-full backdrop-blur-xs transition ${
                          isFav ? "bg-white text-red-500 shadow-md" : "bg-black/30 text-white hover:bg-white hover:text-red-500"
                        }`}
                        title="Bookmark vehicle"
                      >
                        <HeartIcon className="h-3.5 w-3.5" filled={isFav} />
                      </button>
                    </div>

                    {/* Vehicle Title & Variant */}
                    <div className="mt-3.5 flex items-start justify-between">
                      <div>
                        <div className="flex items-center space-x-1.5 text-[11px] font-semibold uppercase tracking-wider text-blue-600">
                          <span>{vehicle.make}</span>
                          <span className="text-slate-300">•</span>
                          <span className="text-slate-400 font-normal">{vehicle.category}</span>
                        </div>
                        <h3 className="mt-0.5 text-base font-bold text-slate-900 leading-tight">
                          {vehicle.model}
                        </h3>
                        <p className="text-xs text-slate-400 truncate">{vehicle.variant}</p>
                      </div>

                      {/* Compare Checkbox */}
                      <button
                        onClick={() => onToggleCompare(vehicle)}
                        className={`flex items-center space-x-1 rounded-lg px-2 py-1 text-[11px] font-semibold transition ${
                          isComparing
                            ? "bg-blue-600 text-white shadow-2xs"
                            : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                        }`}
                      >
                        <CompareIcon className="h-3 w-3" />
                        <span>{isComparing ? "Added" : "Compare"}</span>
                      </button>
                    </div>

                    {/* Price & Monthly Estimate */}
                    <div className="mt-3 rounded-2xl bg-slate-50/70 p-3 border border-slate-100">
                      <div className="flex items-baseline justify-between">
                        <span className="text-lg font-extrabold font-mono text-slate-900">
                          {formatINR(vehicle.ex_showroom_price)}
                        </span>
                        <span className="text-[10px] text-slate-400">Ex-Showroom</span>
                      </div>
                      <div className="mt-1 flex items-center justify-between text-[11px] text-slate-500">
                        <span>
                          {vehicle.ev_range_km ? `Range: ${vehicle.ev_range_km} km` : `Mileage: ${vehicle.mileage_kpl} km/l`}
                        </span>
                        <span className="font-medium text-slate-700">{vehicle.transmission}</span>
                      </div>
                    </div>

                    {/* Key Features Preview */}
                    <div className="mt-3 flex flex-wrap gap-1 text-[10px] text-slate-600">
                      {(vehicle.key_features || []).slice(0, 3).map((f, idx) => (
                        <span key={idx} className="rounded-md bg-slate-100 px-2 py-0.5">
                          {f}
                        </span>
                      ))}
                    </div>
                  </div>

                  {/* Bottom Action Buttons */}
                  <div className="mt-4 grid grid-cols-2 gap-2 pt-2 border-t border-slate-100 text-xs font-semibold">
                    <button
                      onClick={() => onSelectVehicleForDetails(vehicle)}
                      className="rounded-xl border border-slate-200 bg-white py-2 text-slate-700 hover:bg-slate-50 transition text-center"
                    >
                      View Specs
                    </button>
                    <button
                      onClick={() => onSelectVehicleForTestDrive(vehicle)}
                      className="rounded-xl bg-blue-600 py-2 text-white shadow-2xs hover:bg-blue-700 transition text-center"
                    >
                      Test Drive
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Floating Compare Tray */}
      {comparingVehicles.length > 0 && (
        <div className="fixed bottom-6 left-1/2 -translate-x-1/2 z-40 flex items-center space-x-4 rounded-2xl border border-slate-900/10 bg-slate-900/95 px-5 py-3 text-white shadow-2xl backdrop-blur-md">
          <div className="flex items-center space-x-2 text-xs">
            <span className="font-semibold text-slate-300">Comparing:</span>
            {comparingVehicles.map((v) => (
              <span key={v.id} className="rounded-md bg-white/20 px-2 py-0.5 font-medium">
                {v.model}
              </span>
            ))}
          </div>

          <div className="flex items-center space-x-2">
            <button
              onClick={onOpenCompareView}
              className="rounded-xl bg-blue-600 px-4 py-1.5 text-xs font-bold text-white hover:bg-blue-700 transition"
            >
              Compare Side-by-Side →
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
