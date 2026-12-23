"""Pydantic v2 data contracts for KRSIP.

Every simulated reading explicitly sets is_simulated=True and data_origin='SIMULATED'.
Engine and wheel thermal ratings are strictly separate and never merged.
"""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field

DataOrigin = Literal["SIMULATED", "REPLAY", "LIVE_HARDWARE"]
SiteType = Literal["sharp_curve", "bridge", "straight"]
VehicleClass = Literal[
    "truck",
    "trailer_tractor",
    "tanker",
    "bus",
    "light_goods_vehicle",
    "other",
]
EnginePosition = Literal["front", "under_cab", "mid", "rear"]
RiskBand = Literal["Low", "Medium", "High", "incomplete"]
ModuleStatus = Literal[
    "ok",
    "warn",
    "critical",
    "not_visible",
    "not_checked",
    "insufficient_baseline",
    "sensor_fault",
    "check_required",
]
AlertDecision = Literal["pending", "confirmed", "dismissed"]
Role = Literal["officer", "supervisor", "admin"]


class VehicleProfileConfig(BaseModel):
    vehicle_class: VehicleClass
    make_model: str = "*"
    engine_position: EnginePosition
    thermal_camera_role: str = "thermal_engine"
    visible_camera_role: str = "visible_left"
    engine_surface_note: str
    engine_roi_visible_xyxy: List[float] = Field(min_length=4, max_length=4)
    axles: int = Field(ge=2, le=8)


class WheelZoneMeasurement(BaseModel):
    wheel_id: str  # e.g. A1-L, A1-R, A2-L, A2-R
    axle_index: int = Field(ge=1)
    side: Literal["L", "R"]
    visible: bool = True
    hub_temp_c: Optional[float] = None
    brake_temp_c: Optional[float] = None
    tyre_temp_c: Optional[float] = None
    delta_ambient_c: Optional[float] = None
    lr_diff_c: Optional[float] = None
    axle_diff_c: Optional[float] = None
    robust_z_score: Optional[float] = None
    baseline_status: Literal["ok", "insufficient_baseline", "not_checked"] = "not_checked"
    status: ModuleStatus = "not_checked"
    flags: List[str] = Field(default_factory=list)


class EngineThermalRating(BaseModel):
    rating: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    confidence: float = Field(ge=0.0, le=1.0)
    status: ModuleStatus
    engine_position: Optional[EnginePosition] = None
    surface_note: Optional[str] = None
    measured_temp_c: Optional[float] = None
    ambient_temp_c: Optional[float] = None
    delta_ambient_c: Optional[float] = None
    robust_z_score: Optional[float] = None
    baseline_status: Literal["ok", "insufficient_baseline", "not_checked"] = "not_checked"
    mapped_thermal_box: Optional[List[float]] = None
    evidence_image_url: Optional[str] = None
    explanation: str
    is_simulated: bool = True
    data_origin: DataOrigin = "SIMULATED"


class WheelThermalRating(BaseModel):
    rating: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    confidence: float = Field(ge=0.0, le=1.0)
    status: ModuleStatus
    worst_wheel_id: Optional[str] = None
    worst_wheel_temp_c: Optional[float] = None
    wheels: List[WheelZoneMeasurement] = Field(default_factory=list)
    evidence_image_url: Optional[str] = None
    explanation: str
    is_simulated: bool = True
    data_origin: DataOrigin = "SIMULATED"


class ModuleRating(BaseModel):
    module: str
    rating: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    confidence: float = Field(ge=0.0, le=1.0)
    status: ModuleStatus
    explanation: str
    details: Dict[str, object] = Field(default_factory=dict)
    is_simulated: bool = True


class VehicleRecord(BaseModel):
    plate: str
    category: VehicleClass
    make_model: str = "UNKNOWN"
    fitness_valid: bool = True
    puc_valid: bool = True
    insurance_valid: bool = True
    permitted_gvw_kg: float = 16000.0
    prior_alerts_count: int = 0
    owner_name_masked: str = "R*** S*** (SIMULATED)"
    owner_contact_masked: str = "+91-XXXXXX1234"
    source: str = "MOCK_VAHAN_PROVIDER"
    is_simulated: bool = True


class SensorHealthItem(BaseModel):
    device_id: str
    site_id: str
    role: str
    status: Literal["online", "offline", "degraded", "stub"]
    monitoring_only: bool = False
    last_heartbeat_utc: datetime
    message: str = ""
    is_simulated: bool = True


class ContributionItem(BaseModel):
    module: str
    rating: Optional[float]
    weight: float
    weighted_points: float
    status: ModuleStatus
    note: str


class CrossSiteTrend(BaseModel):
    previous_site_id: str
    previous_temp_c: float
    current_temp_c: float
    temp_rise_c: float
    flagged: bool
    note: str


class PassPayload(BaseModel):
    pass_id: str
    site_id: str
    lane: int = 1
    captured_at_utc: datetime
    plate_raw: str = ""
    plate_confidence: float = Field(ge=0.0, le=1.0, default=0.0)
    vehicle_class: VehicleClass = "truck"
    make_model: str = "UNKNOWN"
    speed_kmh: float = Field(ge=0.0, le=160.0)
    ambient_temp_c: float = Field(ge=-20.0, le=60.0)
    measured_gvw_kg: Optional[float] = None
    engine_visible: bool = True
    engine_surface_temp_c: Optional[float] = None
    wheel_readings: List[Dict[str, object]] = Field(default_factory=list)
    visual_defects: List[str] = Field(default_factory=list)
    visual_model_evaluated: bool = False
    smoke_detected: bool = False
    thermal_camera_online: bool = True
    wim_online: bool = True
    anpr_online: bool = True
    data_origin: DataOrigin = "SIMULATED"
    is_simulated: bool = True


class RiskAssessment(BaseModel):
    pass_id: str
    site_id: str
    site_type: SiteType
    site_hazard_factor: float
    captured_at_utc: datetime
    plate_display: str
    plate_confidence: float
    vehicle_class: VehicleClass
    make_model: str
    speed_kmh: float
    ambient_temp_c: float
    engine_rating: EngineThermalRating
    wheel_rating: WheelThermalRating
    load_rating: ModuleRating
    visual_rating: ModuleRating
    smoke_rating: ModuleRating
    records_rating: ModuleRating
    acoustic_rating: ModuleRating
    vehicle_score: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    alert_priority: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    risk_band: RiskBand
    coverage_ratio: float = Field(ge=0.0, le=1.0)
    overall_confidence: float = Field(ge=0.0, le=1.0)
    severe_override_reasons: List[str] = Field(default_factory=list)
    contributions: List[ContributionItem] = Field(default_factory=list)
    cross_site_trend: Optional[CrossSiteTrend] = None
    sensor_faults: List[str] = Field(default_factory=list)
    recommended_action: str
    requires_human_review: bool = True
    decision: AlertDecision = "pending"
    visible_evidence_url: Optional[str] = None
    thermal_evidence_url: Optional[str] = None
    vehicle_record: VehicleRecord
    notes: List[Dict[str, str]] = Field(default_factory=list)
    data_origin: DataOrigin = "SIMULATED"
    is_simulated: bool = True
    scenario_label: Optional[str] = None
