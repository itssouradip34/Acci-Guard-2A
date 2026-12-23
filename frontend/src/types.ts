export interface WheelZone {
  wheel_id: string;
  axle_index: number;
  side: "L" | "R";
  visible: boolean;
  hub_temp_c: number | null;
  brake_temp_c: number | null;
  tyre_temp_c: number | null;
  delta_ambient_c: number | null;
  lr_diff_c: number | null;
  axle_diff_c: number | null;
  robust_z_score: number | null;
  baseline_status: string;
  status: string;
  flags: string[];
}

interface EngineRating {
  rating: number | null;
  confidence: number;
  status: string;
  engine_position: string | null;
  surface_note: string | null;
  measured_temp_c: number | null;
  ambient_temp_c: number | null;
  delta_ambient_c: number | null;
  robust_z_score: number | null;
  baseline_status: string;
  explanation: string;
  is_simulated: boolean;
}

interface WheelRating {
  rating: number | null;
  confidence: number;
  status: string;
  worst_wheel_id: string | null;
  worst_wheel_temp_c: number | null;
  wheels: WheelZone[];
  explanation: string;
  is_simulated: boolean;
}

interface ModuleRating {
  module: string;
  rating: number | null;
  confidence: number;
  status: string;
  explanation: string;
  is_simulated: boolean;
}

interface VehicleRecord {
  plate: string;
  category: string;
  make_model: string;
  fitness_valid: boolean;
  puc_valid: boolean;
  insurance_valid: boolean;
  permitted_gvw_kg: number;
  prior_alerts_count: number;
  owner_name_masked: string;
  owner_contact_masked: string;
  source: string;
  is_simulated: boolean;
}

interface ContributionItem {
  module: string;
  rating: number | null;
  weight: number;
  weighted_points: number;
  status: string;
  note: string;
}

export interface RiskAssessment {
  pass_id: string;
  site_id: string;
  site_type: string;
  site_hazard_factor: number;
  captured_at_utc: string;
  plate_display: string;
  plate_confidence: number;
  vehicle_class: string;
  make_model: string;
  speed_kmh: number;
  ambient_temp_c: number;
  engine_rating: EngineRating;
  wheel_rating: WheelRating;
  load_rating: ModuleRating;
  visual_rating: ModuleRating;
  smoke_rating: ModuleRating;
  records_rating: ModuleRating;
  acoustic_rating: ModuleRating;
  vehicle_score: number | null;
  alert_priority: number | null;
  risk_band: "Low" | "Medium" | "High" | "incomplete";
  coverage_ratio: number;
  overall_confidence: number;
  severe_override_reasons: string[];
  contributions: ContributionItem[];
  cross_site_trend: { previous_site_id: string; previous_temp_c: number; current_temp_c: number; temp_rise_c: number; flagged: boolean; note: string } | null;
  sensor_faults: string[];
  recommended_action: string;
  requires_human_review: boolean;
  decision: "pending" | "confirmed" | "dismissed";
  visible_evidence_url: string | null;
  thermal_evidence_url: string | null;
  vehicle_record: VehicleRecord;
  notes: { actor: string; ts_utc: string; text: string }[];
  data_origin: string;
  is_simulated: boolean;
  scenario_label?: string | null;
}

export interface SiteInfo {
  site_id: string;
  name: string;
  site_type: string;
  hazard_factor: number;
  location: { lat: number; lng: number; corridor: string };
  placement: { screening_before_hazard: boolean; safe_inspection_bay: boolean; recent_braking_expected: boolean };
  alert_count: number;
  high_count: number;
  incomplete_count: number;
}

export interface SensorHealthItem {
  device_id: string;
  site_id: string;
  role: string;
  status: string;
  monitoring_only: boolean;
  last_heartbeat_utc: string;
  message: string;
  is_simulated: boolean;
}

export interface AuditResponse {
  integrity_valid: boolean;
  checked_entries: number;
  integrity_message: string;
  entries: { id: number; ts_utc: string; actor: string; role: string; action: string; target: string; prev_hash: string; entry_hash: string }[];
}

export interface SessionUser {
  token: string;
  username: string;
  role: "officer" | "supervisor" | "admin";
  expiresAt: string;
}
