"""Transparent, config-driven risk engine.

- Never merges engine and wheel temperatures into one thermal number.
- Separates coverage_ratio and overall_confidence.
- Missing signals are 'not_checked' (never zero risk). Too little checked -> 'incomplete'.
- One severe finding forces High regardless of weighted average.
- alert_priority = min(100, vehicle_score * site_hazard_factor).
"""

from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np

from backend.adapters import StubAcousticAdapter
from backend.baselines import BaselineStore
from backend.config_loader import get_site_config, load_risk_rules
from backend.contracts import (
    ContributionItem,
    CrossSiteTrend,
    ModuleRating,
    PassPayload,
    RiskAssessment,
    RiskBand,
)
from backend.plate_validator import format_plate_display
from backend.records_provider import VehicleRecordsProvider
from backend.thermal import score_engine_thermal, score_wheel_thermal


def _clamp(v: float) -> float:
    return round(max(0.0, min(100.0, v)), 1)


def _score_load(pass_payload: PassPayload, permitted_gvw_kg: float) -> tuple[ModuleRating, Optional[float]]:
    if not pass_payload.wim_online:
        return (
            ModuleRating(
                module="load",
                rating=None,
                confidence=0.0,
                status="sensor_fault",
                explanation="Weigh-in-motion unit offline — load not checked.",
                is_simulated=pass_payload.is_simulated,
            ),
            None,
        )
    if pass_payload.measured_gvw_kg is None or permitted_gvw_kg <= 0:
        return (
            ModuleRating(
                module="load",
                rating=None,
                confidence=0.0,
                status="not_checked",
                explanation="Load measurement unavailable — not checked.",
                is_simulated=pass_payload.is_simulated,
            ),
            None,
        )
    margin_kg = pass_payload.measured_gvw_kg - permitted_gvw_kg
    overload_pct = (margin_kg / permitted_gvw_kg) * 100.0
    if overload_pct <= 0:
        return (
            ModuleRating(
                module="load",
                rating=5.0,
                confidence=0.82,
                status="ok",
                explanation=f"Measured {pass_payload.measured_gvw_kg:,.0f} kg vs permitted {permitted_gvw_kg:,.0f} kg (within limit).",
                details={"measured_gvw_kg": pass_payload.measured_gvw_kg, "permitted_gvw_kg": permitted_gvw_kg, "overload_pct": round(overload_pct, 1)},
                is_simulated=pass_payload.is_simulated,
            ),
            overload_pct,
        )
    rating = _clamp(20.0 + overload_pct * 2.8)
    status = "critical" if overload_pct >= 20.0 else "warn"
    return (
        ModuleRating(
            module="load",
            rating=rating,
            confidence=0.78 if pass_payload.speed_kmh <= 55 else 0.62,
            status=status,  # type: ignore[arg-type]
            explanation=f"Overload of +{overload_pct:.1f}% ({pass_payload.measured_gvw_kg:,.0f} kg vs permitted {permitted_gvw_kg:,.0f} kg).",
            details={"measured_gvw_kg": pass_payload.measured_gvw_kg, "permitted_gvw_kg": permitted_gvw_kg, "overload_pct": round(overload_pct, 1)},
            is_simulated=pass_payload.is_simulated,
        ),
        overload_pct,
    )


def _score_visual(pass_payload: PassPayload) -> ModuleRating:
    if not pass_payload.visual_model_evaluated:
        return ModuleRating(
            module="visual_condition",
            rating=None,
            confidence=0.0,
            status="not_checked",
            explanation="Visual defect model not yet trained/evaluated — marked not checked.",
            is_simulated=pass_payload.is_simulated,
        )
    if not pass_payload.visual_defects:
        return ModuleRating(
            module="visual_condition",
            rating=0.0,
            confidence=0.70,
            status="ok",
            explanation="No evaluated visible wheel/tyre/body defects flagged.",
            is_simulated=pass_payload.is_simulated,
        )
    rating = _clamp(35.0 + 25.0 * len(pass_payload.visual_defects))
    return ModuleRating(
        module="visual_condition",
        rating=rating,
        confidence=0.68,
        status="warn" if rating < 75 else "critical",
        explanation=f"Visible defect(s): {', '.join(pass_payload.visual_defects)}.",
        details={"defects": pass_payload.visual_defects},
        is_simulated=pass_payload.is_simulated,
    )


def _score_smoke(pass_payload: PassPayload) -> ModuleRating:
    if pass_payload.smoke_detected:
        return ModuleRating(
            module="smoke",
            rating=40.0,
            confidence=0.55,
            status="check_required",
            explanation="Visible smoke plume flagged — check required only (does not prove emission violation).",
            is_simulated=pass_payload.is_simulated,
        )
    return ModuleRating(
        module="smoke",
        rating=None,
        confidence=0.0,
        status="not_checked",
        explanation="Smoke check stub — no evaluated smoke event.",
        is_simulated=pass_payload.is_simulated,
    )


def _score_records(record_fitness: bool, record_puc: bool, record_ins: bool, prior_alerts: int, is_sim: bool) -> tuple[ModuleRating, int]:
    expired = []
    if not record_fitness:
        expired.append("Fitness")
    if not record_puc:
        expired.append("PUC")
    if not record_ins:
        expired.append("Insurance")
    score = len(expired) * 28.0 + min(20.0, prior_alerts * 6.0)
    rating = _clamp(score)
    status = "critical" if len(expired) >= 2 else ("warn" if expired else "ok")
    msg = (
        f"Expired/invalid: {', '.join(expired)}. Prior alerts: {prior_alerts}."
        if expired
        else f"Fitness, PUC, and Insurance valid (MOCK). Prior alerts: {prior_alerts}."
    )
    return (
        ModuleRating(
            module="records",
            rating=rating,
            confidence=0.90,
            status=status,  # type: ignore[arg-type]
            explanation=msg,
            details={"expired": expired, "prior_alerts": prior_alerts},
            is_simulated=is_sim,
        ),
        len(expired),
    )


def assess_pass(
    pass_payload: PassPayload,
    *,
    baselines: BaselineStore,
    records_provider: VehicleRecordsProvider,
    previous_temp_record: Optional[Dict[str, object]] = None,
    radiometric_engine_frame: Optional[np.ndarray] = None,
    scenario_label: Optional[str] = None,
) -> RiskAssessment:
    site_cfg = get_site_config(pass_payload.site_id)
    rules = load_risk_rules()
    weights: Dict[str, float] = rules["weights"]
    bands = rules["bands"]
    ov = rules["overrides"]
    cov_cfg = rules["coverage"]

    record = records_provider.lookup(
        pass_payload.plate_raw,
        fallback_class=pass_payload.vehicle_class,
        make_model=pass_payload.make_model,
    )
    if pass_payload.make_model == "UNKNOWN" and record.make_model != "UNKNOWN":
        pass_payload = pass_payload.model_copy(update={"make_model": record.make_model})

    engine_r = score_engine_thermal(pass_payload, site_cfg, baselines, radiometric_engine_frame)
    wheel_r = score_wheel_thermal(pass_payload, site_cfg, baselines)
    load_r, overload_pct = _score_load(pass_payload, record.permitted_gvw_kg)
    visual_r = _score_visual(pass_payload)
    smoke_r = _score_smoke(pass_payload)
    records_r, expired_count = _score_records(
        record.fitness_valid,
        record.puc_valid,
        record.insurance_valid,
        record.prior_alerts_count,
        pass_payload.is_simulated,
    )
    acoustic_r = StubAcousticAdapter().analyse(pass_payload.pass_id)

    sensor_faults: List[str] = []
    if not pass_payload.thermal_camera_online:
        sensor_faults.append("Thermal camera offline")
    if not pass_payload.wim_online:
        sensor_faults.append("Weigh-in-motion unit offline")
    if not pass_payload.anpr_online:
        sensor_faults.append("ANPR camera offline")

    module_map = {
        "engine": (engine_r.rating, engine_r.confidence, engine_r.status, engine_r.explanation),
        "wheels": (wheel_r.rating, wheel_r.confidence, wheel_r.status, wheel_r.explanation),
        "load": (load_r.rating, load_r.confidence, load_r.status, load_r.explanation),
        "visual_condition": (visual_r.rating, visual_r.confidence, visual_r.status, visual_r.explanation),
        "smoke": (smoke_r.rating, smoke_r.confidence, smoke_r.status, smoke_r.explanation),
        "records": (records_r.rating, records_r.confidence, records_r.status, records_r.explanation),
    }

    total_possible_weight = sum(float(weights.get(k, 0.0)) for k in module_map)
    avail_weight = 0.0
    weighted_sum = 0.0
    conf_values: List[float] = []
    contributions: List[ContributionItem] = []

    for mod_name, (m_rating, m_conf, m_status, m_note) in module_map.items():
        w = float(weights.get(mod_name, 0.0))
        if m_rating is not None:
            avail_weight += w
            pts = m_rating * w
            weighted_sum += pts
            conf_values.append(m_conf)
            contributions.append(ContributionItem(module=mod_name, rating=m_rating, weight=w, weighted_points=round(pts, 2), status=m_status, note=m_note))
        else:
            contributions.append(ContributionItem(module=mod_name, rating=None, weight=w, weighted_points=0.0, status=m_status, note=m_note))

    coverage_ratio = round(avail_weight / total_possible_weight, 2) if total_possible_weight > 0 else 0.0
    overall_conf = round(sum(conf_values) / len(conf_values), 2) if conf_values else 0.0

    # Severe-finding override
    override_reasons: List[str] = []
    if wheel_r.rating is not None and wheel_r.rating >= float(ov["severe_wheel_rating"]):
        override_reasons.append(f"Severe wheel thermal finding ({wheel_r.worst_wheel_id}: {wheel_r.worst_wheel_temp_c}°C, rating {wheel_r.rating})")
    if engine_r.rating is not None and engine_r.rating >= float(ov["severe_engine_rating"]):
        override_reasons.append(f"Severe engine outer-surface heat (rating {engine_r.rating})")
    if overload_pct is not None and overload_pct >= float(ov["severe_overload_pct"]):
        override_reasons.append(f"Severe overload (+{overload_pct:.1f}%)")
    if expired_count >= int(ov["severe_records_expired_count"]):
        override_reasons.append("Fitness, PUC, and Insurance all expired")

    # Cross-site rising temperature trend
    trend: Optional[CrossSiteTrend] = None
    cur_peak = wheel_r.worst_wheel_temp_c
    if previous_temp_record and cur_peak is not None:
        prev_t = float(previous_temp_record.get("temp_c", 0.0))  # type: ignore[arg-type]
        rise = round(cur_peak - prev_t, 1)
        rise_warn = float(rules["cross_site_trend"]["rise_warn_c"])
        trend = CrossSiteTrend(
            previous_site_id=str(previous_temp_record["site_id"]),
            previous_temp_c=prev_t,
            current_temp_c=cur_peak,
            temp_rise_c=rise,
            flagged=rise >= rise_warn,
            note=(
                f"Rising wheel temperature +{rise:.1f}°C since {previous_temp_record['site_id']}."
                if rise >= rise_warn
                else f"Temperature change {rise:+.1f}°C since {previous_temp_record['site_id']}."
            ),
        )

    hazard_factor = float(site_cfg["hazard_factor"])
    required_mods = set(cov_cfg.get("required_for_complete", []))
    missing_required = [m for m in required_mods if module_map[m][0] is None and module_map[m][2] == "sensor_fault"]

    if missing_required or coverage_ratio < float(cov_cfg["min_coverage_ratio"]):
        vehicle_score = round(weighted_sum / avail_weight, 1) if avail_weight > 0 else None
        priority = _clamp(vehicle_score * hazard_factor) if vehicle_score is not None else None
        risk_band: RiskBand = "incomplete"
        action = "Do not treat as clear. Inspect sensor fault and perform manual screening if vehicle is heavy or suspect."
    else:
        vehicle_score = _clamp(weighted_sum / avail_weight) if avail_weight > 0 else 0.0
        priority = _clamp(vehicle_score * hazard_factor)
        if override_reasons or vehicle_score >= float(bands["high_min"]):
            risk_band = "High"
            if override_reasons:
                priority = max(priority, _clamp(float(bands["high_min"]) * min(1.35, hazard_factor)))
            action = "Refer to safe inspection bay for human officer verification of brakes, wheel hubs, engine exterior, and load weight."
        elif vehicle_score >= float(bands["medium_min"]):
            risk_band = "Medium"
            action = "Advisory referral: human officer visual/thermal spot-check recommended before entering hazard."
        else:
            risk_band = "Low"
            action = "Routine passage. No immediate referral required (human officer retains discretion)."

    return RiskAssessment(
        pass_id=pass_payload.pass_id,
        site_id=pass_payload.site_id,
        site_type=site_cfg["site_type"],
        site_hazard_factor=hazard_factor,
        captured_at_utc=pass_payload.captured_at_utc,
        plate_display=format_plate_display(pass_payload.plate_raw) if pass_payload.anpr_online else "UNREADABLE",
        plate_confidence=round(pass_payload.plate_confidence, 2) if pass_payload.anpr_online else 0.0,
        vehicle_class=pass_payload.vehicle_class,
        make_model=pass_payload.make_model,
        speed_kmh=pass_payload.speed_kmh,
        ambient_temp_c=pass_payload.ambient_temp_c,
        engine_rating=engine_r,
        wheel_rating=wheel_r,
        load_rating=load_r,
        visual_rating=visual_r,
        smoke_rating=smoke_r,
        records_rating=records_r,
        acoustic_rating=acoustic_r,
        vehicle_score=vehicle_score,
        alert_priority=priority,
        risk_band=risk_band,
        coverage_ratio=coverage_ratio,
        overall_confidence=overall_conf,
        severe_override_reasons=override_reasons,
        contributions=contributions,
        cross_site_trend=trend,
        sensor_faults=sensor_faults,
        recommended_action=action,
        requires_human_review=True,
        decision="pending",
        visible_evidence_url=f"/api/v1/evidence/{pass_payload.pass_id}/visible.png",
        thermal_evidence_url=f"/api/v1/evidence/{pass_payload.pass_id}/thermal.png",
        vehicle_record=record,
        data_origin=pass_payload.data_origin,
        is_simulated=pass_payload.is_simulated,
        scenario_label=scenario_label,
    )
