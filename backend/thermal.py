"""Radiometric thermal screening with strictly separate engine and wheel ratings.

- Requires float32 Celsius radiometric arrays (never colour thermal video).
- Projects visible-camera ROIs into thermal pixel space via calibrated 3x3 homography.
- Engine zone hidden -> status='not_visible' (never normal).
- Wheels measured individually (hub, brake, tyre), compared L-vs-R on same axle,
  axle-vs-axle, and against confirmed-normal class baseline.
- Worst wheel is never masked by an average.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from backend.baselines import BaselineStore
from backend.config_loader import resolve_vehicle_profile
from backend.contracts import (
    EngineThermalRating,
    PassPayload,
    WheelThermalRating,
    WheelZoneMeasurement,
)


def map_visible_box_to_thermal(
    bbox_xyxy: Sequence[float],
    matrix_3x3: Sequence[Sequence[float]],
    thermal_resolution: Tuple[int, int] = (160, 120),
) -> List[float]:
    """Project a visible [x1, y1, x2, y2] box into calibrated thermal coordinates."""
    if len(bbox_xyxy) != 4:
        raise ValueError("bbox_xyxy must have 4 values")
    x1, y1, x2, y2 = [float(v) for v in bbox_xyxy]
    h_mat = np.asarray(matrix_3x3, dtype=np.float64)
    if h_mat.shape != (3, 3) or abs(float(np.linalg.det(h_mat))) < 1e-12:
        raise ValueError("Homography matrix must be invertible 3x3")

    corners = np.array([[x1, y1, 1.0], [x2, y1, 1.0], [x2, y2, 1.0], [x1, y2, 1.0]], dtype=np.float64)
    proj = (h_mat @ corners.T).T
    w = proj[:, 2]
    if np.any(np.abs(w) < 1e-9):
        raise ValueError("Projective division near zero")
    xs = proj[:, 0] / w
    ys = proj[:, 1] / w
    max_w, max_h = float(thermal_resolution[0]), float(thermal_resolution[1])
    return [
        round(max(0.0, min(max_w, float(np.min(xs)))), 2),
        round(max(0.0, min(max_h, float(np.min(ys)))), 2),
        round(max(0.0, min(max_w, float(np.max(xs)))), 2),
        round(max(0.0, min(max_h, float(np.max(ys)))), 2),
    ]


def validate_radiometric_matrix(arr: np.ndarray) -> None:
    """Reject colour RGB/BGR thermal images — require 2D numeric temperature array."""
    if not isinstance(arr, np.ndarray) or arr.ndim != 2 or not np.issubdtype(arr.dtype, np.floating):
        raise ValueError("Radiometric thermal input must be a 2D float temperature matrix (°C), not colour video.")


def _clamp_0_100(val: float) -> float:
    return round(max(0.0, min(100.0, val)), 1)


def score_engine_thermal(
    pass_payload: PassPayload,
    site_cfg: Dict[str, object],
    baselines: BaselineStore,
    radiometric_frame: Optional[np.ndarray] = None,
) -> EngineThermalRating:
    if not pass_payload.thermal_camera_online:
        return EngineThermalRating(
            rating=None,
            confidence=0.0,
            status="sensor_fault",
            explanation="Thermal camera offline — engine zone not checked.",
            is_simulated=pass_payload.is_simulated,
            data_origin=pass_payload.data_origin,
        )

    profile = resolve_vehicle_profile(pass_payload.vehicle_class, pass_payload.make_model)
    cal = site_cfg["homography_calibration"]  # type: ignore[index]
    mapped = map_visible_box_to_thermal(
        profile.engine_roi_visible_xyxy,
        cal["matrix_3x3"],  # type: ignore[index]
        tuple(cal["thermal_resolution"]),  # type: ignore[index,arg-type]
    )

    if not pass_payload.engine_visible:
        return EngineThermalRating(
            rating=None,
            confidence=0.0,
            status="not_visible",
            engine_position=profile.engine_position,
            surface_note=profile.engine_surface_note,
            ambient_temp_c=pass_payload.ambient_temp_c,
            mapped_thermal_box=mapped,
            explanation=f"Engine outer zone ({profile.engine_position}: {profile.engine_surface_note}) is occluded/not visible; never marked normal.",
            is_simulated=pass_payload.is_simulated,
            data_origin=pass_payload.data_origin,
        )

    if radiometric_frame is not None:
        validate_radiometric_matrix(radiometric_frame)
        x1, y1, x2, y2 = [int(round(v)) for v in mapped]
        roi = radiometric_frame[max(0, y1):max(y1 + 1, y2), max(0, x1):max(x1 + 1, x2)]
        temp_c = float(np.percentile(roi, 90)) if roi.size else float(pass_payload.engine_surface_temp_c or pass_payload.ambient_temp_c)
    elif pass_payload.engine_surface_temp_c is not None:
        temp_c = float(pass_payload.engine_surface_temp_c)
    else:
        return EngineThermalRating(
            rating=None,
            confidence=0.0,
            status="not_checked",
            engine_position=profile.engine_position,
            surface_note=profile.engine_surface_note,
            mapped_thermal_box=mapped,
            explanation="No radiometric engine measurement received.",
            is_simulated=pass_payload.is_simulated,
            data_origin=pass_payload.data_origin,
        )

    delta_c = temp_c - pass_payload.ambient_temp_c
    th = site_cfg["thresholds"]  # type: ignore[index]
    warn_d = float(th["engine_warn_delta_c"])  # type: ignore[arg-type]
    crit_d = float(th["engine_crit_delta_c"])  # type: ignore[arg-type]

    bkey = baselines.bucket_key(
        vehicle_class=pass_payload.vehicle_class,
        engine_position=profile.engine_position,
        component="engine",
        site_id=pass_payload.site_id,
        ambient_temp_c=pass_payload.ambient_temp_c,
        speed_kmh=pass_payload.speed_kmh,
    )
    b_res = baselines.evaluate(bkey, delta_c)

    if delta_c <= warn_d * 0.75:
        score = (delta_c / max(warn_d, 1.0)) * 22.0
    elif delta_c <= warn_d:
        score = 22.0 + ((delta_c - warn_d * 0.75) / max(warn_d * 0.25, 1.0)) * 23.0
    elif delta_c <= crit_d:
        score = 45.0 + ((delta_c - warn_d) / max(crit_d - warn_d, 1.0)) * 40.0
    else:
        score = 85.0 + ((delta_c - crit_d) / 25.0) * 15.0

    if b_res.status == "ok" and b_res.robust_z is not None and b_res.robust_z > 2.5:
        score = max(score, 48.0 + min(45.0, (b_res.robust_z - 2.5) * 12.0))

    rating = _clamp_0_100(score)
    if b_res.status == "insufficient_baseline" and rating < 45.0:
        status = "insufficient_baseline"
        note_extra = f" Baseline insufficient ({b_res.sample_count}/{b_res.min_required} normal samples)."
    elif rating >= 75.0:
        status = "critical"
        note_extra = ""
    elif rating >= 45.0:
        status = "warn"
        note_extra = ""
    else:
        status = "ok"
        note_extra = ""

    z_txt = f", robust z={b_res.robust_z:.2f}" if b_res.robust_z is not None else ""
    return EngineThermalRating(
        rating=rating,
        confidence=0.86 if b_res.status == "ok" else 0.68,
        status=status,  # type: ignore[arg-type]
        engine_position=profile.engine_position,
        surface_note=profile.engine_surface_note,
        measured_temp_c=round(temp_c, 1),
        ambient_temp_c=round(pass_payload.ambient_temp_c, 1),
        delta_ambient_c=round(delta_c, 1),
        robust_z_score=b_res.robust_z,
        baseline_status=b_res.status,  # type: ignore[arg-type]
        mapped_thermal_box=mapped,
        explanation=(
            f"Outer surface ({profile.engine_position}: {profile.engine_surface_note}) "
            f"measured {temp_c:.1f}°C (ΔT {delta_c:+.1f}°C vs ambient{z_txt}).{note_extra}"
        ),
        is_simulated=pass_payload.is_simulated,
        data_origin=pass_payload.data_origin,
    )


def score_wheel_thermal(
    pass_payload: PassPayload,
    site_cfg: Dict[str, object],
    baselines: BaselineStore,
) -> WheelThermalRating:
    if not pass_payload.thermal_camera_online:
        return WheelThermalRating(
            rating=None,
            confidence=0.0,
            status="sensor_fault",
            explanation="Thermal camera offline — wheels not checked.",
            is_simulated=pass_payload.is_simulated,
            data_origin=pass_payload.data_origin,
        )

    if not pass_payload.wheel_readings:
        return WheelThermalRating(
            rating=None,
            confidence=0.0,
            status="not_checked",
            explanation="No radiometric wheel measurements received.",
            is_simulated=pass_payload.is_simulated,
            data_origin=pass_payload.data_origin,
        )

    profile = resolve_vehicle_profile(pass_payload.vehicle_class, pass_payload.make_model)
    th = site_cfg["thresholds"]  # type: ignore[index]
    hot_d = float(th["wheel_hot_delta_c"])  # type: ignore[arg-type]
    sev_d = float(th["wheel_severe_delta_c"])  # type: ignore[arg-type]
    lr_warn = float(th["wheel_lr_diff_warn_c"])  # type: ignore[arg-type]
    lr_crit = float(th["wheel_lr_diff_crit_c"])  # type: ignore[arg-type]
    cold_max = float(th["wheel_cold_delta_max_c"])  # type: ignore[arg-type]
    cold_peer_diff = float(th["wheel_cold_peer_diff_c"])  # type: ignore[arg-type]
    braking_expected = bool(site_cfg["placement"]["recent_braking_expected"])  # type: ignore[index]

    wheels: List[WheelZoneMeasurement] = []
    for raw in pass_payload.wheel_readings:
        visible = bool(raw.get("visible", True))
        brake_t = float(raw["brake_temp_c"]) if raw.get("brake_temp_c") is not None else None
        hub_t = float(raw["hub_temp_c"]) if raw.get("hub_temp_c") is not None else None
        tyre_t = float(raw["tyre_temp_c"]) if raw.get("tyre_temp_c") is not None else None
        rep_t = max([t for t in (brake_t, hub_t, tyre_t) if t is not None], default=None)
        delta_amb = (rep_t - pass_payload.ambient_temp_c) if (visible and rep_t is not None) else None
        wheels.append(
            WheelZoneMeasurement(
                wheel_id=str(raw["wheel_id"]),
                axle_index=int(raw["axle_index"]),  # type: ignore[arg-type]
                side=str(raw["side"]),  # type: ignore[arg-type]
                visible=visible,
                hub_temp_c=round(hub_t, 1) if hub_t is not None else None,
                brake_temp_c=round(brake_t, 1) if brake_t is not None else None,
                tyre_temp_c=round(tyre_t, 1) if tyre_t is not None else None,
                delta_ambient_c=round(delta_amb, 1) if delta_amb is not None else None,
                status="ok" if visible and rep_t is not None else "not_visible",
            )
        )

    axle_groups: Dict[int, List[WheelZoneMeasurement]] = {}
    for w in wheels:
        axle_groups.setdefault(w.axle_index, []).append(w)

    visible_deltas = [w.delta_ambient_c for w in wheels if w.delta_ambient_c is not None]
    axle_means: Dict[int, float] = {}
    for ax, grp in axle_groups.items():
        ds = [w.delta_ambient_c for w in grp if w.delta_ambient_c is not None]
        if ds:
            axle_means[ax] = sum(ds) / len(ds)

    worst_score = 0.0
    worst_wheel: Optional[WheelZoneMeasurement] = None
    any_insufficient = False

    for w in wheels:
        if not w.visible or w.delta_ambient_c is None:
            continue
        score = 0.0
        flags: List[str] = []

        # 1. Baseline comparison
        bkey = baselines.bucket_key(
            vehicle_class=pass_payload.vehicle_class,
            engine_position=profile.engine_position,
            component="wheel_brake",
            site_id=pass_payload.site_id,
            ambient_temp_c=pass_payload.ambient_temp_c,
            speed_kmh=pass_payload.speed_kmh,
        )
        b_res = baselines.evaluate(bkey, w.delta_ambient_c)
        w.baseline_status = b_res.status  # type: ignore[assignment]
        w.robust_z_score = b_res.robust_z
        if b_res.status == "insufficient_baseline":
            any_insufficient = True

        # 2. Hot wheel check (absolute rise above ambient)
        if w.delta_ambient_c >= sev_d:
            score = max(score, 88.0 + min(12.0, (w.delta_ambient_c - sev_d) * 0.4))
            flags.append("SEVERE_HOT_WHEEL")
        elif w.delta_ambient_c >= hot_d:
            score = max(score, 48.0 + ((w.delta_ambient_c - hot_d) / max(sev_d - hot_d, 1.0)) * 38.0)
            flags.append("HOT_WHEEL")
        else:
            score = max(score, (max(0.0, w.delta_ambient_c) / max(hot_d, 1.0)) * 22.0)

        # 3. Left-vs-right on same axle
        peers = [p for p in axle_groups[w.axle_index] if p.wheel_id != w.wheel_id and p.delta_ambient_c is not None]
        if peers:
            peer_d = peers[0].delta_ambient_c or 0.0
            diff = abs(w.delta_ambient_c - peer_d)
            w.lr_diff_c = round(diff, 1)
            if diff >= lr_crit and w.delta_ambient_c > peer_d:
                score = max(score, 80.0)
                flags.append("HIGH_LR_ASYMMETRY")
            elif diff >= lr_warn and w.delta_ambient_c > peer_d:
                score = max(score, 52.0)
                flags.append("LR_ASYMMETRY")

            # 4. Unusually cold wheel after braking zone (brake possibly not engaging)
            if braking_expected and (w.delta_ambient_c <= cold_max and (peer_d - w.delta_ambient_c) >= cold_peer_diff):
                score = max(score, 62.0)
                flags.append("COLD_WHEEL_POST_BRAKING")

        # 5. Axle-vs-axle comparison
        other_axles = [m for ax, m in axle_means.items() if ax != w.axle_index]
        if other_axles:
            ref_ax = sum(other_axles) / len(other_axles)
            ax_diff = w.delta_ambient_c - ref_ax
            w.axle_diff_c = round(ax_diff, 1)
            if ax_diff >= 28.0:
                score = max(score, 60.0)
                flags.append("AXLE_OUTLIER_HOT")

        # 6. Robust z-score bump (hot or cold in braking zone)
        if b_res.status == "ok" and b_res.robust_z is not None:
            if b_res.robust_z >= 4.0:
                score = max(score, 82.0)
                flags.append("BASELINE_Z_HIGH")
            elif b_res.robust_z >= 2.5:
                score = max(score, 50.0)
                flags.append("BASELINE_Z_WARN")
            elif braking_expected and b_res.robust_z <= -2.5:
                score = max(score, 60.0)
                flags.append("BASELINE_Z_COLD")

        w.flags = flags
        if score >= 75.0:
            w.status = "critical"
        elif score >= 45.0:
            w.status = "warn"
        elif b_res.status == "insufficient_baseline":
            w.status = "insufficient_baseline"
        else:
            w.status = "ok"

        if score >= worst_score:
            worst_score = score
            worst_wheel = w

    rating = _clamp_0_100(worst_score)  # Worst wheel is NEVER hidden by averaging!
    if worst_wheel is None or not visible_deltas:
        return WheelThermalRating(
            rating=None,
            confidence=0.0,
            status="not_visible",
            wheels=wheels,
            explanation="No wheel zones visible in thermal frame.",
            is_simulated=pass_payload.is_simulated,
            data_origin=pass_payload.data_origin,
        )

    worst_temp = max(
        [t for t in (worst_wheel.brake_temp_c, worst_wheel.hub_temp_c, worst_wheel.tyre_temp_c) if t is not None],
        default=None,
    )
    if rating >= 75.0:
        overall_status = "critical"
    elif rating >= 45.0:
        overall_status = "warn"
    elif any_insufficient:
        overall_status = "insufficient_baseline"
    else:
        overall_status = "ok"

    flag_str = ", ".join(worst_wheel.flags) if worst_wheel.flags else "within normal band"
    return WheelThermalRating(
        rating=rating,
        confidence=0.88 if not any_insufficient else 0.65,
        status=overall_status,  # type: ignore[arg-type]
        worst_wheel_id=worst_wheel.wheel_id,
        worst_wheel_temp_c=worst_temp,
        wheels=wheels,
        explanation=(
            f"Worst wheel {worst_wheel.wheel_id} ({worst_temp:.1f}°C, ΔT {worst_wheel.delta_ambient_c:+.1f}°C) — "
            f"{flag_str}. Rated by worst wheel, never averaged."
        ),
        is_simulated=pass_payload.is_simulated,
        data_origin=pass_payload.data_origin,
    )
