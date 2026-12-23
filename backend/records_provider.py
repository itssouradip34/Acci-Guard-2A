"""VehicleRecordsProvider interface + synthetic mock (VAHAN/Sarathi integration is LATER)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict

from backend.contracts import VehicleClass, VehicleRecord
from backend.plate_validator import format_plate_display, normalize_plate


class VehicleRecordsProvider(ABC):
    @abstractmethod
    def lookup(self, plate: str, fallback_class: VehicleClass = "truck", make_model: str = "UNKNOWN") -> VehicleRecord:
        raise NotImplementedError


_MOCK_RECORDS: Dict[str, Dict[str, object]] = {
    "WBXX1001": {"category": "truck", "make_model": "TATA-PRIMA-2825", "permitted_gvw_kg": 28000, "fitness_valid": True, "puc_valid": True, "insurance_valid": True, "prior_alerts_count": 0},
    "WBXX1002": {"category": "truck", "make_model": "ASHOK-LEYLAND-2820", "permitted_gvw_kg": 28000, "fitness_valid": True, "puc_valid": True, "insurance_valid": True, "prior_alerts_count": 1},
    "WBXX1003": {"category": "truck", "make_model": "TATA-SIGNA-3518", "permitted_gvw_kg": 35000, "fitness_valid": True, "puc_valid": True, "insurance_valid": True, "prior_alerts_count": 1},
    "WBXX1004": {"category": "trailer_tractor", "make_model": "TATA-PRIMA-4625", "permitted_gvw_kg": 46000, "fitness_valid": True, "puc_valid": False, "insurance_valid": True, "prior_alerts_count": 2},
    "WBXX1005": {"category": "bus", "make_model": "VOLVO-B11R-REAR", "permitted_gvw_kg": 18000, "fitness_valid": True, "puc_valid": True, "insurance_valid": True, "prior_alerts_count": 0},
    "WBXX1006": {"category": "tanker", "make_model": "EICHER-PRO-6028", "permitted_gvw_kg": 28000, "fitness_valid": True, "puc_valid": True, "insurance_valid": True, "prior_alerts_count": 0},
    "WBXX1007": {"category": "trailer_tractor", "make_model": "ASHOK-5525-TT", "permitted_gvw_kg": 40000, "fitness_valid": False, "puc_valid": False, "insurance_valid": True, "prior_alerts_count": 3},
    "WBXX1008": {"category": "truck", "make_model": "TATA-LPT-1916", "permitted_gvw_kg": 19000, "fitness_valid": True, "puc_valid": True, "insurance_valid": True, "prior_alerts_count": 0},
    "WBXX1009": {"category": "truck", "make_model": "BHARATBENZ-2823", "permitted_gvw_kg": 28000, "fitness_valid": True, "puc_valid": True, "insurance_valid": True, "prior_alerts_count": 1},
}


class MockVehicleRecordsProvider(VehicleRecordsProvider):
    """Synthetic records lookup with masked owner details. No real VAHAN/Sarathi call."""

    def lookup(self, plate: str, fallback_class: VehicleClass = "truck", make_model: str = "UNKNOWN") -> VehicleRecord:
        norm = normalize_plate(plate)
        entry = _MOCK_RECORDS.get(norm)
        if entry:
            return VehicleRecord(
                plate=format_plate_display(norm),
                category=entry["category"],  # type: ignore[arg-type]
                make_model=str(entry["make_model"]),
                fitness_valid=bool(entry["fitness_valid"]),
                puc_valid=bool(entry["puc_valid"]),
                insurance_valid=bool(entry["insurance_valid"]),
                permitted_gvw_kg=float(entry["permitted_gvw_kg"]),  # type: ignore[arg-type]
                prior_alerts_count=int(entry["prior_alerts_count"]),  # type: ignore[arg-type]
                owner_name_masked="K*** T*** Logistics (SIMULATED)",
                owner_contact_masked="+91-XXXXXX4321",
                source="MOCK_VAHAN_PROVIDER",
                is_simulated=True,
            )
        return VehicleRecord(
            plate=format_plate_display(norm),
            category=fallback_class,
            make_model=make_model,
            fitness_valid=True,
            puc_valid=True,
            insurance_valid=True,
            permitted_gvw_kg=28000.0 if fallback_class in ("truck", "tanker") else 18000.0,
            prior_alerts_count=0,
            owner_name_masked="S*** C*** Transport (SIMULATED)",
            owner_contact_masked="+91-XXXXXX9876",
            source="MOCK_VAHAN_PROVIDER",
            is_simulated=True,
        )
