"""Ultralytics YOLO detector & ANPR adapter with SHA-256 weight verification and SIMULATED stub.

LICENCE NOTICE:
Ultralytics YOLO code and default weights are licensed under AGPL-3.0 (strong copyleft).
Before closed-source or government network/edge deployment, obtain an Ultralytics Enterprise
Licence or publish source code under AGPL-3.0 terms.

No ResQGuard code or weights are used. Until newly trained, evaluated, and hash-verified weights
are supplied, detection and ANPR operate as clearly marked SIMULATED stubs.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.contracts import VehicleClass


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def verify_model_sha256(model_path: Path, expected_sha256: str) -> bool:
    """Supply-chain guard: refuse to load weights whose SHA-256 does not match config."""
    if not model_path.exists():
        return False
    exp = (expected_sha256 or "").strip().lower()
    if len(exp) != 64 or exp.startswith("todo"):
        return False
    return compute_sha256(model_path) == exp


@dataclass
class DetectionResult:
    vehicle_class: VehicleClass
    bbox_xyxy: List[float]
    confidence: float
    is_simulated: bool
    model_source: str


class UltralyticsYoloAdapter:
    """Wraps Ultralytics YOLO for visible-camera vehicle & plate detection (never thermal directly)."""

    def __init__(self, model_path: Optional[str] = None, expected_sha256: Optional[str] = None) -> None:
        self.enabled = os.getenv("KRSIP_USE_YOLO_MODELS", "false").lower() == "true"
        self.model_path = Path(model_path or os.getenv("KRSIP_YOLO_MODEL_PATH", "./models/krsip_vehicle_yolo11n.pt"))
        self.expected_sha256 = expected_sha256 or os.getenv("KRSIP_YOLO_MODEL_SHA256", "")
        self._model: Any = None
        self.load_status = "stub_disabled"

    def load_if_verified(self) -> str:
        if not self.enabled:
            self.load_status = "stub_disabled"
            return self.load_status
        if not verify_model_sha256(self.model_path, self.expected_sha256):
            self.load_status = "rejected_unverified_hash_or_missing"
            return self.load_status
        cache_dir = Path(".cache/ultralytics").resolve()
        cache_dir.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("YOLO_CONFIG_DIR", str(cache_dir))
        from ultralytics import YOLO  # Deferred import (AGPL-3.0)

        self._model = YOLO(str(self.model_path))
        self.load_status = "loaded_verified"
        return self.load_status

    def detect_visible(self, image_bgr: Any = None) -> List[DetectionResult]:
        if self._model is None or image_bgr is None:
            return [
                DetectionResult(
                    vehicle_class="truck",
                    bbox_xyxy=[80.0, 90.0, 540.0, 240.0],
                    confidence=0.91,
                    is_simulated=True,
                    model_source="SIMULATED_YOLO_STUB",
                )
            ]
        # Real Ultralytics visible-camera inference path (post-training/evaluation only)
        results = self._model(image_bgr, verbose=False)
        out: List[DetectionResult] = []
        allowed = {"truck", "trailer_tractor", "tanker", "bus", "light_goods_vehicle", "other"}
        for r in results:
            for box in r.boxes:
                cls_name = str(r.names.get(int(box.cls[0]), "other"))
                vcls = cls_name if cls_name in allowed else "other"
                xyxy = [round(float(v), 2) for v in box.xyxy[0].tolist()]
                out.append(
                    DetectionResult(
                        vehicle_class=vcls,  # type: ignore[arg-type]
                        bbox_xyxy=xyxy,
                        confidence=round(float(box.conf[0]), 3),
                        is_simulated=False,
                        model_source="ULTRALYTICS_YOLO_VERIFIED",
                    )
                )
        return out

    def metadata(self) -> Dict[str, object]:
        return {
            "family": "Ultralytics YOLO (visible cameras only)",
            "licence": "AGPL-3.0 (Enterprise Licence required for closed-source deployment)",
            "enabled": self.enabled,
            "model_path": str(self.model_path),
            "hash_verified": verify_model_sha256(self.model_path, self.expected_sha256),
            "status": self.load_status,
            "resqguard_weights_reused": False,
        }
