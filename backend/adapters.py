"""Hardware adapter interfaces, simulators, replay loader, and Acoustic stub.

Real lane hardware replaces each simulator through configuration without changing pipeline code.
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

from backend.contracts import ModuleRating, PassPayload


class DeviceAdapter(ABC):
    device_id: str
    role: str

    @abstractmethod
    def health(self) -> Dict[str, Any]:
        raise NotImplementedError


class ThermalCameraAdapter(DeviceAdapter):
    """Radiometric thermal adapter: MUST return float32 temperatures in Celsius."""

    def __init__(self, device_id: str, role: str = "thermal_wheels") -> None:
        self.device_id = device_id
        self.role = role

    @abstractmethod
    def capture_radiometric_frame(self, pass_payload: PassPayload) -> np.ndarray:
        raise NotImplementedError

    def health(self) -> Dict[str, Any]:
        return {"device_id": self.device_id, "role": self.role, "status": "online", "is_simulated": True}


class SimulatedThermalCameraAdapter(ThermalCameraAdapter):
    """Generates calibrated synthetic float32 °C radiometric arrays (never RGB colormaps)."""

    def capture_radiometric_frame(self, pass_payload: PassPayload) -> np.ndarray:
        if not pass_payload.thermal_camera_online:
            raise RuntimeError(f"Thermal camera {self.device_id} is offline")
        from backend.config_loader import get_site_config, resolve_vehicle_profile
        from backend.thermal import map_visible_box_to_thermal

        frame = np.full((120, 160), float(pass_payload.ambient_temp_c), dtype=np.float32)
        if pass_payload.engine_visible and pass_payload.engine_surface_temp_c is not None:
            profile = resolve_vehicle_profile(pass_payload.vehicle_class, pass_payload.make_model)
            cal = get_site_config(pass_payload.site_id)["homography_calibration"]
            x1, y1, x2, y2 = [
                int(round(v))
                for v in map_visible_box_to_thermal(
                    profile.engine_roi_visible_xyxy,
                    cal["matrix_3x3"],
                    tuple(cal["thermal_resolution"]),
                )
            ]
            frame[max(0, y1):max(y1 + 1, y2), max(0, x1):max(x1 + 1, x2)] = float(pass_payload.engine_surface_temp_c)
        return frame

    def health(self) -> Dict[str, Any]:
        return {"device_id": self.device_id, "role": self.role, "status": "online", "is_simulated": True}


class ReplayFileAdapter:
    """Replays recorded JSON vehicle-pass bundles with synchronised pass_id and timestamps."""

    def __init__(self, replay_path: Path) -> None:
        self.replay_path = replay_path

    def load_passes(self) -> List[PassPayload]:
        raw = json.loads(self.replay_path.read_text(encoding="utf-8"))
        out: List[PassPayload] = []
        for item in raw:
            item["data_origin"] = "REPLAY"
            item["is_simulated"] = bool(item.get("is_simulated", True))
            out.append(PassPayload(**item))
        return out


class AcousticAdapter(ABC):
    """Placeholder interface for future roadside acoustic anomaly module."""

    @abstractmethod
    def analyse(self, pass_id: str) -> ModuleRating:
        raise NotImplementedError


class StubAcousticAdapter(AcousticAdapter):
    def analyse(self, pass_id: str) -> ModuleRating:
        return ModuleRating(
            module="acoustic",
            rating=None,
            confidence=0.0,
            status="not_checked",
            explanation="Acoustic module interface stub (later phase — not checked).",
            details={"pass_id": pass_id},
            is_simulated=True,
        )
