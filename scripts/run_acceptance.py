"""Single-command acceptance test runner for all 9 required KRSIP scenarios.

Runs each scenario through the real thermal screening, baseline, and risk engine code paths,
asserts expected outcomes, and persists them into the DB so every scenario appears on the dashboard.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.adapters import SimulatedThermalCameraAdapter
from backend.baselines import BaselineStore
from backend.config_loader import load_all_sites
from backend.contracts import PassPayload
from backend.records_provider import MockVehicleRecordsProvider
from backend.risk_engine import assess_pass
from backend.storage import KrsipStore


def _make_wheels(
    axles: int = 3,
    brake_base: float = 52.0,
    overrides: Dict[str, float] | None = None,
) -> List[Dict[str, object]]:
    ov = overrides or {}
    out: List[Dict[str, object]] = []
    for ax in range(1, axles + 1):
        for side in ("L", "R"):
            wid = f"A{ax}-{side}"
            bt = ov.get(wid, brake_base)
            out.append({
                "wheel_id": wid,
                "axle_index": ax,
                "side": side,
                "visible": True,
                "hub_temp_c": round(bt - 4.0, 1),
                "brake_temp_c": round(bt, 1),
                "tyre_temp_c": round(bt - 10.0, 1),
            })
    return out


def run_all_scenarios(store: KrsipStore | None = None, *, reset_simulated: bool = True) -> List[Dict[str, object]]:
    store = store or KrsipStore()
    if reset_simulated:
        store.clear_simulated_alerts()

    baselines = BaselineStore()
    baselines.seed_synthetic_normals(list(load_all_sites().keys()))
    provider = MockVehicleRecordsProvider()
    cam = SimulatedThermalCameraAdapter("CAM-TH-SIM-01")
    t0 = datetime.now(timezone.utc) - timedelta(minutes=30)

    specs = [
        ("1. Normal truck -> Low", PassPayload(
            pass_id="SIM-ACC-01", site_id="SITE-STR-01", captured_at_utc=t0 + timedelta(minutes=1),
            plate_raw="WB-XX-1001", plate_confidence=0.96, vehicle_class="truck",
            speed_kmh=42, ambient_temp_c=33, measured_gvw_kg=24000,
            engine_surface_temp_c=67, wheel_readings=_make_wheels(3, 54),
        )),
        ("2. Hot engine, normal wheels -> engine rises only", PassPayload(
            pass_id="SIM-ACC-02", site_id="SITE-STR-01", captured_at_utc=t0 + timedelta(minutes=3),
            plate_raw="WB-XX-1002", plate_confidence=0.95, vehicle_class="truck",
            speed_kmh=42, ambient_temp_c=33, measured_gvw_kg=25000,
            engine_surface_temp_c=112, wheel_readings=_make_wheels(3, 54),
        )),
        ("3. One hot wheel, normal engine -> wheel rises & ID'd", PassPayload(
            pass_id="SIM-ACC-03", site_id="SITE-CRV-01", captured_at_utc=t0 + timedelta(minutes=5),
            plate_raw="WB-XX-1003", plate_confidence=0.94, vehicle_class="truck",
            speed_kmh=42, ambient_temp_c=33, measured_gvw_kg=26000,
            engine_surface_temp_c=67, wheel_readings=_make_wheels(3, 54, {"A2-R": 122}),
        )),
        ("4. One cold wheel after braking zone -> flagged", PassPayload(
            pass_id="SIM-ACC-04", site_id="SITE-CRV-01", captured_at_utc=t0 + timedelta(minutes=7),
            plate_raw="WB-XX-1004", plate_confidence=0.93, vehicle_class="trailer_tractor",
            speed_kmh=42, ambient_temp_c=33, measured_gvw_kg=38000,
            engine_surface_temp_c=70, wheel_readings=_make_wheels(4, 56, {"A3-L": 35}),
        )),
        ("5. Rear-engine bus -> rear engine ROI read", PassPayload(
            pass_id="SIM-ACC-05", site_id="SITE-STR-01", captured_at_utc=t0 + timedelta(minutes=9),
            plate_raw="WB-XX-1005", plate_confidence=0.97, vehicle_class="bus", make_model="VOLVO-B11R-REAR",
            speed_kmh=42, ambient_temp_c=33, measured_gvw_kg=15500,
            engine_surface_temp_c=68, wheel_readings=_make_wheels(2, 53),
        )),
        ("6. Engine zone hidden -> not_visible, not normal", PassPayload(
            pass_id="SIM-ACC-06", site_id="SITE-STR-01", captured_at_utc=t0 + timedelta(minutes=11),
            plate_raw="WB-XX-1006", plate_confidence=0.92, vehicle_class="tanker",
            speed_kmh=42, ambient_temp_c=33, measured_gvw_kg=26000,
            engine_visible=False, engine_surface_temp_c=None, wheel_readings=_make_wheels(3, 54),
        )),
        ("7. Overloaded + hot brake approaching bridge -> High", PassPayload(
            pass_id="SIM-ACC-07", site_id="SITE-BRG-01", captured_at_utc=t0 + timedelta(minutes=13),
            plate_raw="WB-XX-1007", plate_confidence=0.95, vehicle_class="trailer_tractor",
            speed_kmh=42, ambient_temp_c=33, measured_gvw_kg=54000, smoke_detected=True,
            engine_surface_temp_c=72, wheel_readings=_make_wheels(4, 58, {"A4-R": 128}),
        )),
        ("8. Thermal camera offline -> incomplete + sensor fault", PassPayload(
            pass_id="SIM-ACC-08", site_id="SITE-BRG-01", captured_at_utc=t0 + timedelta(minutes=15),
            plate_raw="WB-XX-1008", plate_confidence=0.90, vehicle_class="truck",
            speed_kmh=42, ambient_temp_c=33, measured_gvw_kg=17000,
            thermal_camera_online=False, engine_surface_temp_c=None, wheel_readings=[],
        )),
    ]

    # Scenario 9: identical readings at straight, sharp_curve, and bridge
    base_kwargs = dict(
        plate_raw="WB-XX-1009", plate_confidence=0.95, vehicle_class="truck",
        speed_kmh=42.0, ambient_temp_c=33.0, measured_gvw_kg=30500.0,
        engine_surface_temp_c=78.0, wheel_readings=_make_wheels(3, 56, {"A2-L": 86}),
    )
    specs.extend([
        ("9a. Same readings @ straight (priority x0.90)", PassPayload(pass_id="SIM-ACC-09-STR", site_id="SITE-STR-01", captured_at_utc=t0 + timedelta(minutes=18), **base_kwargs)),
        ("9b. Same readings @ sharp_curve (priority x1.25)", PassPayload(pass_id="SIM-ACC-09-CRV", site_id="SITE-CRV-01", captured_at_utc=t0 + timedelta(minutes=21), **base_kwargs)),
        ("9c. Same readings @ bridge (priority x1.35)", PassPayload(pass_id="SIM-ACC-09-BRG", site_id="SITE-BRG-01", captured_at_utc=t0 + timedelta(minutes=24), **base_kwargs)),
    ])

    results: List[Dict[str, object]] = []
    by_id = {}
    for label, p in specs:
        frame = cam.capture_radiometric_frame(p) if p.thermal_camera_online else None
        prev = store.get_last_wheel_temp_for_plate(p.plate_raw, p.pass_id)
        a = assess_pass(p, baselines=baselines, records_provider=provider, previous_temp_record=prev, radiometric_engine_frame=frame, scenario_label=label)
        store.save_assessment(a)
        by_id[p.pass_id] = a
        results.append({
            "label": label,
            "pass_id": a.pass_id,
            "risk_band": a.risk_band,
            "engine_rating": a.engine_rating.rating,
            "engine_status": a.engine_rating.status,
            "wheel_rating": a.wheel_rating.rating,
            "worst_wheel": a.wheel_rating.worst_wheel_id,
            "vehicle_score": a.vehicle_score,
            "alert_priority": a.alert_priority,
            "coverage": a.coverage_ratio,
        })

    # Verify all 9 acceptance assertions
    assert by_id["SIM-ACC-01"].risk_band == "Low"
    assert (by_id["SIM-ACC-02"].engine_rating.rating or 0) > 70 and (by_id["SIM-ACC-02"].wheel_rating.rating or 100) < 25
    assert (by_id["SIM-ACC-03"].wheel_rating.rating or 0) > 80 and by_id["SIM-ACC-03"].wheel_rating.worst_wheel_id == "A2-R" and (by_id["SIM-ACC-03"].engine_rating.rating or 100) < 25
    a3l = next(w for w in by_id["SIM-ACC-04"].wheel_rating.wheels if w.wheel_id == "A3-L")
    assert "COLD_WHEEL_POST_BRAKING" in a3l.flags and by_id["SIM-ACC-04"].wheel_rating.worst_wheel_id == "A3-L"
    assert by_id["SIM-ACC-05"].engine_rating.engine_position == "rear" and (by_id["SIM-ACC-05"].engine_rating.measured_temp_c or 0) == 68.0
    assert by_id["SIM-ACC-06"].engine_rating.status == "not_visible" and by_id["SIM-ACC-06"].engine_rating.rating is None
    assert by_id["SIM-ACC-07"].risk_band == "High"
    assert by_id["SIM-ACC-08"].risk_band == "incomplete" and "Thermal camera offline" in by_id["SIM-ACC-08"].sensor_faults
    s9, c9, b9 = by_id["SIM-ACC-09-STR"], by_id["SIM-ACC-09-CRV"], by_id["SIM-ACC-09-BRG"]
    assert s9.vehicle_score == c9.vehicle_score == b9.vehicle_score
    assert (s9.alert_priority or 0) < (c9.alert_priority or 0) < (b9.alert_priority or 0)

    store.append_audit("system_acceptance", "admin", "acceptance_seeded", "9_scenarios", {"count": len(results)})
    return results


if __name__ == "__main__":
    out = run_all_scenarios()
    print("=== KRSIP ACCEPTANCE SCENARIOS (ALL PASSED) ===")
    for r in out:
        print(
            f"{r['pass_id']:<15} | band={r['risk_band']:<10} | eng={str(r['engine_rating']):<5} ({r['engine_status']}) | "
            f"whl={str(r['wheel_rating']):<5} ({r['worst_wheel']}) | score={str(r['vehicle_score']):<5} | prio={str(r['alert_priority']):<5} | {r['label']}"
        )
