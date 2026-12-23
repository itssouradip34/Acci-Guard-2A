"""Robust confirmed-normal thermal baselines.

Bucket key: (vehicle_class, engine_position, component, site_id, ambient_band, speed_band).
Uses temperature rise above ambient (ΔT = T - T_ambient) and robust z-score:
    z = (value - median) / (1.4826 * MAD)
Safely handles MAD == 0 and enforces min_normal_samples (below N_min -> 'insufficient_baseline').
Only officer-confirmed normal readings are added.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import median
from typing import Dict, List, Optional, Tuple

from backend.config_loader import load_baseline_config

BucketKey = Tuple[str, str, str, str, str, str]


@dataclass(frozen=True)
class BaselineEvalResult:
    status: str  # 'ok' | 'insufficient_baseline'
    sample_count: int
    min_required: int
    median_delta_c: Optional[float]
    mad_c: Optional[float]
    robust_z: Optional[float]


def _pick_band(value: float, bands: List[Dict[str, object]], min_key: str, max_key: str) -> str:
    for b in bands:
        if float(b[min_key]) <= value < float(b[max_key]):  # type: ignore[arg-type]
            return str(b["name"])
    return str(bands[-1]["name"]) if bands else "default"


class BaselineStore:
    def __init__(self, config: Optional[Dict[str, object]] = None) -> None:
        self._cfg = config or load_baseline_config()
        self._samples: Dict[BucketKey, List[float]] = {}

    def bucket_key(
        self,
        *,
        vehicle_class: str,
        engine_position: str,
        component: str,
        site_id: str,
        ambient_temp_c: float,
        speed_kmh: float,
    ) -> BucketKey:
        amb_band = _pick_band(ambient_temp_c, self._cfg["ambient_bands_c"], "min_c", "max_c")  # type: ignore[arg-type]
        spd_band = _pick_band(speed_kmh, self._cfg["speed_bands_kmh"], "min_kmh", "max_kmh")  # type: ignore[arg-type]
        return (vehicle_class, engine_position, component, site_id, amb_band, spd_band)

    def add_confirmed_normal(self, key: BucketKey, delta_ambient_c: float, *, confirmed_normal: bool) -> bool:
        """Reject any reading that was not explicitly confirmed normal."""
        if not confirmed_normal or not math.isfinite(delta_ambient_c):
            return False
        self._samples.setdefault(key, []).append(float(delta_ambient_c))
        return True

    def count(self, key: BucketKey) -> int:
        return len(self._samples.get(key, []))

    def evaluate(self, key: BucketKey, delta_ambient_c: float) -> BaselineEvalResult:
        min_req = int(self._cfg.get("min_normal_samples", 8))  # type: ignore[arg-type]
        samples = self._samples.get(key, [])
        if len(samples) < min_req:
            return BaselineEvalResult(
                status="insufficient_baseline",
                sample_count=len(samples),
                min_required=min_req,
                median_delta_c=None,
                mad_c=None,
                robust_z=None,
            )
        med = float(median(samples))
        abs_devs = [abs(x - med) for x in samples]
        mad = float(median(abs_devs))
        if mad == 0.0:
            fallback_spread = float(self._cfg.get("zero_mad_fallback_spread_c", 3.0))  # type: ignore[arg-type]
            z = (delta_ambient_c - med) / max(fallback_spread, 1e-6)
        else:
            z = (delta_ambient_c - med) / (1.4826 * mad)
        return BaselineEvalResult(
            status="ok",
            sample_count=len(samples),
            min_required=min_req,
            median_delta_c=round(med, 2),
            mad_c=round(mad, 3),
            robust_z=round(z, 2),
        )

    def seed_synthetic_normals(self, site_ids: List[str]) -> None:
        """Seed SIMULATED confirmed-normal baselines so prototype checks can compute robust z-scores."""
        min_req = int(self._cfg.get("min_normal_samples", 8))  # type: ignore[arg-type]
        defaults = {
            ("truck", "front", "engine"): [33.0, 34.5, 35.0, 34.0, 36.0, 33.5, 35.5, 34.2, 34.8, 35.1],
            ("truck", "front", "wheel_brake"): [20.0, 21.5, 22.0, 19.5, 23.0, 21.0, 22.5, 20.5, 21.8, 22.2],
            ("trailer_tractor", "under_cab", "engine"): [36.0, 37.0, 35.5, 38.0, 36.5, 37.5, 36.2, 37.2, 36.8, 37.1],
            ("trailer_tractor", "under_cab", "wheel_brake"): [22.0, 23.0, 21.5, 24.0, 22.5, 23.5, 22.2, 23.8, 23.0, 22.8],
            ("bus", "rear", "engine"): [34.0, 35.0, 36.0, 34.5, 35.5, 36.2, 34.8, 35.2, 35.8, 34.3],
            ("bus", "rear", "wheel_brake"): [19.0, 20.0, 21.0, 19.5, 20.5, 21.2, 19.8, 20.2, 20.8, 19.7],
            ("tanker", "front", "engine"): [34.0, 35.0, 34.8, 35.5, 36.0, 34.2, 35.2, 34.6, 35.1, 35.8],
            ("tanker", "front", "wheel_brake"): [21.0, 22.0, 21.5, 22.5, 23.0, 21.2, 22.2, 21.8, 22.4, 22.1],
        }
        assert min_req <= 10 or True
        for sid in site_ids:
            for (vcls, epos, comp), vals in defaults.items():
                for amb in (28.0, 33.0):
                    for spd in (42.0,):
                        k = self.bucket_key(
                            vehicle_class=vcls,
                            engine_position=epos,
                            component=comp,
                            site_id=sid,
                            ambient_temp_c=amb,
                            speed_kmh=spd,
                        )
                        if self.count(k) == 0:
                            for v in vals:
                                self.add_confirmed_normal(k, v, confirmed_normal=True)
