"""YAML configuration loader for sites, vehicle profiles, baselines, risk rules, and retention."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from backend.contracts import VehicleClass, VehicleProfileConfig

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT_DIR / "config"


def _load_yaml(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def load_all_sites() -> Dict[str, Dict[str, Any]]:
    sites: Dict[str, Dict[str, Any]] = {}
    for p in sorted((CONFIG_DIR / "sites").glob("*.yaml")):
        cfg = _load_yaml(p)
        sites[cfg["site_id"]] = cfg
    return sites


def get_site_config(site_id: str) -> Dict[str, Any]:
    sites = load_all_sites()
    if site_id not in sites:
        raise KeyError(f"Unknown site_id: {site_id}")
    return sites[site_id]


@lru_cache(maxsize=1)
def load_vehicle_profiles() -> List[VehicleProfileConfig]:
    raw = _load_yaml(CONFIG_DIR / "vehicle_profiles.yaml")
    return [VehicleProfileConfig(**item) for item in raw.get("profiles", [])]


def resolve_vehicle_profile(
    vehicle_class: VehicleClass,
    make_model: Optional[str] = None,
) -> VehicleProfileConfig:
    """Resolve exact make/model override first; fall back to class wildcard."""
    profiles = load_vehicle_profiles()
    model_norm = (make_model or "").strip().upper()
    if model_norm and model_norm != "UNKNOWN":
        for p in profiles:
            if p.vehicle_class == vehicle_class and p.make_model.upper() == model_norm:
                return p
    for p in profiles:
        if p.vehicle_class == vehicle_class and p.make_model == "*":
            return p
    for p in profiles:
        if p.vehicle_class == "other":
            return p
    return profiles[0]


def load_risk_rules() -> Dict[str, Any]:
    return _load_yaml(CONFIG_DIR / "risk_rules.yaml")


def load_baseline_config() -> Dict[str, Any]:
    return _load_yaml(CONFIG_DIR / "baselines.yaml")


def load_retention_config() -> Dict[str, Any]:
    return _load_yaml(CONFIG_DIR / "retention.yaml")


def save_risk_rules(new_rules: Dict[str, Any]) -> None:
    target = CONFIG_DIR / "risk_rules.yaml"
    with target.open("w", encoding="utf-8") as fh:
        yaml.safe_dump(new_rules, fh, sort_keys=False)
