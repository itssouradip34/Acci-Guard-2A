"""Core tests: baselines (MAD=0, N_min, confirmed-normal only), thermal separation, and all 9 acceptance scenarios."""

from __future__ import annotations

import numpy as np
import pytest

from backend.baselines import BaselineStore
from backend.storage import KrsipStore
from backend.thermal import validate_radiometric_matrix
from scripts.run_acceptance import run_all_scenarios


def test_baseline_zero_mad_and_insufficient_samples() -> None:
    store = BaselineStore({"min_normal_samples": 4, "zero_mad_fallback_spread_c": 3.0, "ambient_bands_c": [{"name": "warm", "min_c": 20, "max_c": 50}], "speed_bands_kmh": [{"name": "med", "min_kmh": 0, "max_kmh": 100}]})
    k = store.bucket_key(vehicle_class="truck", engine_position="front", component="engine", site_id="S1", ambient_temp_c=30, speed_kmh=40)

    # Below N_min -> insufficient_baseline (never normal)
    store.add_confirmed_normal(k, 35.0, confirmed_normal=True)
    store.add_confirmed_normal(k, 35.0, confirmed_normal=False)  # Rejected!
    assert store.count(k) == 1
    assert store.evaluate(k, 35.0).status == "insufficient_baseline"

    # Reach N_min with identical values (MAD == 0)
    for _ in range(3):
        store.add_confirmed_normal(k, 35.0, confirmed_normal=True)
    res = store.evaluate(k, 41.0)
    assert res.status == "ok"
    assert res.mad_c == 0.0
    assert res.robust_z == pytest.approx(2.0)


def test_reject_rgb_colour_thermal_array() -> None:
    rgb = np.zeros((120, 160, 3), dtype=np.uint8)
    with pytest.raises(ValueError):
        validate_radiometric_matrix(rgb)
    rad = np.full((120, 160), 33.0, dtype=np.float32)
    validate_radiometric_matrix(rad)


def test_all_nine_acceptance_scenarios() -> None:
    tmp_store = KrsipStore("sqlite:///:memory:")
    results = run_all_scenarios(store=tmp_store, reset_simulated=True)
    assert len(results) == 11  # 8 single scenarios + 3 variants of scenario 9
    by_id = {r["pass_id"]: r for r in results}
    assert by_id["SIM-ACC-01"]["risk_band"] == "Low"
    assert by_id["SIM-ACC-02"]["engine_rating"] > 70 and by_id["SIM-ACC-02"]["wheel_rating"] < 25
    assert by_id["SIM-ACC-03"]["worst_wheel"] == "A2-R"
    assert by_id["SIM-ACC-06"]["engine_status"] == "not_visible"
    assert by_id["SIM-ACC-07"]["risk_band"] == "High"
    assert by_id["SIM-ACC-08"]["risk_band"] == "incomplete"
    assert by_id["SIM-ACC-09-STR"]["alert_priority"] < by_id["SIM-ACC-09-CRV"]["alert_priority"] < by_id["SIM-ACC-09-BRG"]["alert_priority"]
