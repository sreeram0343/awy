export interface Vehicle {
  id: string;
  make: string;
  model: string;
  variant: string;
  category: string;
  body_type?: string;
  fuel_type: string;
  transmission: string;
  ex_showroom_price: number;
  ncap_rating?: number;
  mileage_kpl?: number;
  ev_range_km?: number;
  seating_capacity?: number;
  engine_capacity_cc?: number;
  battery_capacity_kwh?: number;
  airbags_count?: number;
  ground_clearance_mm?: number;
  boot_space_litres?: number;
  warranty_years?: number;
  year?: number;
  key_features?: string[];
  verified_source?: string;
  image_url?: string;
}
