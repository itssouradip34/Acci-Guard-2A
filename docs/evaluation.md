# Evaluation Plan & Prototype Status (`docs/evaluation.md`)

> No real-world accuracy figures are invented or claimed. All metrics in this prototype run on **`SIMULATED`** synthetic data only.

## Required Metrics Before Real Deployment (`TODO`)
For each module (`anpr`, `vehicle_class`, `engine_thermal`, `wheel_thermal`, `load`, `visual_condition`, `smoke`, future `acoustic`):
- Precision, recall, F1, false-alarm rate per 1,000 passes
- Slice breakdown: day, night, rain/fog, speed bands, ambient temperature bands, vehicle class
- **Missed-fault auditing:** Randomly inspect unflagged passes (officer confirm/dismiss rates on flagged alerts alone cannot measure false negatives)
- Calibration error for confidence scores and WIM tolerances vs static weighbridge

## Prototype Acceptance Verification
Run `python scripts/run_acceptance.py` to execute all 9 required scenarios end-to-end through the real thermal screening, baseline, and risk engine code paths and persist them into the database for dashboard inspection.

## Model Status
| Module | Current Prototype Status | Weights Hash Check |
| --- | --- | --- |
| Vehicle & component detection (Ultralytics YOLO) | `SIMULATED` stub (interface wired; ready for fine-tuned weights) | Enforced (`KRSIP_YOLO_MODEL_SHA256`) |
| ANPR plate detector + OCR | `SIMULATED` stub + Indian/WB regex validator | Enforced (`KRSIP_ANPR_MODEL_SHA256`) |
| Radiometric engine & wheel thermal | **Live deterministic math** on float32 °C arrays (`SIMULATED` inputs) | N/A |
| Baseline store (robust MAD) | **Live** (confirmed-normal only; `N_min` enforced) | N/A |
| Risk engine | **Live** rule engine (weights marked unvalidated `TODO`) | N/A |
| Acoustic anomaly | Interface + stub (`not_checked`) | N/A |
| Cabin / driver monitoring | **Excluded — not built** | N/A |
