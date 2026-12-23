# Kolkata Road Safety Intelligence Platform (KRSIP) — Acci-GUARD Project Specification

> Approved prototype specification consolidating `KRSIP_Functionality_and_Working.md` and updated user requirements (2026-12-23).
> **Core principle:** KRSIP *flags and refers*. No automatic fines, stopping, or interception. A human officer reviews every alert (`requires_human_review = true`).

## 1. Approved Updates & Decisions (Recorded)
1. **Branding & UI Palette (from `acci_guard_logo.svg`):**
   - Primary header / deep blue: `#0B2C66` (dark navy `#082047`)
   - Accent / saffron: `#E66E00` / `#F47700` (used sparingly for active borders, focus indicators, and brand stripe)
   - Positive / restrained deep green: `#157A3C` (paired with icon and text label)
   - Surface / background: `#FFFFFF` cards on `#F4F6F9` light grey canvas
   - Strictly **no** RGB/neon/glow/glass effects, gradients on UI chrome, decorative animations, or "AI" imagery.
   - Do **not** use the State Emblem or any police/government logo without written authorisation.
   - Typography: Noto Sans (system fallback safe offline); English active now, i18n keys structured for Bengali (`bn`) and Hindi (`hi`).
   - Accessibility: GIGW-aligned keyboard navigation, visible focus outlines, WCAG contrast, status always rendered with icon + text label + colour.
2. **Detection Models:**
   - User-approved choice: **Ultralytics YOLO** family (behind a clean `DetectorAdapter` interface).
   - **Licence obligation (AGPL-3.0):** Ultralytics YOLO code and weights default to **AGPL-3.0** (strong copyleft). Deploying KRSIP as a closed-source network/API or edge service requires either releasing source under AGPL-3.0 or purchasing an **Ultralytics Enterprise Licence**. Recorded as an open legal/procurement `TODO` before real deployment.
   - **Zero ResQGuard reuse:** No ResQGuard code or `.pt` weights are copied or loaded. Until newly trained, evaluated, hash-verified weights are placed in `models/`, detection and ANPR operate as clearly marked `SIMULATED` stubs.
   - Never run visible-trained models directly on thermal frames. Detect vehicles/components on visible frames and project ROIs into the calibrated radiometric thermal frame via per-site 3x3 homography.
3. **Screening Sites:**
   - Three site types supported via YAML configs: `sharp_curve`, `bridge`, `straight`.
   - For `sharp_curve` and `bridge`, the screening gantry is positioned **before** the hazard with a safe inspection bay; cameras on the hazard itself are marked `monitoring_only`.
   - Cross-site vehicle pass tracking detects rising temperature trends across sites.
4. **Radiometric Thermal Screening (Two Separate Ratings):**
   - Engine and wheel temperatures are **never** merged into one number. Each produces its own 0–100 rating, confidence, evidence image reference, and explanation.
   - Requires numeric radiometric data (float32 °C per pixel); colour thermal video is rejected for measurement.
   - **Engine rating:** uses configurable `config/vehicle_profiles.yaml` (class, optional make/model override, engine position `front|under_cab|mid|rear`, camera visibility, ROI). Hidden zones return `not_visible` (never normal). Measures outer surfaces only.
   - **Wheel rating:** measures each visible wheel separately (hub, brake area, tyre), compares left-vs-right on same axle, axle-vs-axle, and against class baseline. Flags unusually hot wheels and, after braking zones, unusually cold wheels (possible non-working brake). Worst wheel is never hidden by an average.
5. **Baselines:**
   - Bucketed by `(vehicle_class, engine_position, component, site_id, ambient_band, speed_band)`.
   - Uses temperature rise above ambient (`ΔT = T - T_ambient`) and robust score `(value - median) / (1.4826 * MAD)` with safe `MAD = 0` handling.
   - Minimum sample threshold `N_min` (configurable, unvalidated `TODO`). Below `N_min`: status is `insufficient_baseline`, never `normal`.
   - Only officer-confirmed **normal** readings are inserted into baselines.
6. **Risk Engine:**
   - Separate ratings: `engine`, `wheels`, `load`, `visual_condition`, `smoke` (`check_required` flag only), `records`, plus `acoustic` stub interface.
   - Cabin and driver monitoring: **explicitly excluded (do not build)**.
   - Transparent weighted rules over available signals (0–100). `alert_priority = min(100, vehicle_score * site_hazard_factor)`.
   - Severe finding override (e.g. extreme wheel temperature or severe overload) forces `High` regardless of average.
   - Coverage and confidence reported separately. Missing signals = `not_checked` (never zero risk). Below min coverage = `incomplete`.
   - Bands: `Low`, `Medium`, `High`. All weights and thresholds are unvalidated placeholders marked `TODO`.
7. **Simulated Data Labelling:**
   - Synthetic plates use `WB-XX-1234` format.
   - Every simulated value carries `is_simulated: true` / `data_origin: "SIMULATED"` in API payloads, DB records, and UI badges.
8. **Cloud & API Keys:**
   - Portable Infrastructure-as-Code targeting **AWS Mumbai (`ap-south-1`)** in `infra/terraform/`.
   - Local prototype runs 100% locally with no paid keys. Department must confirm cloud provider, MeitY empanelment, and data residency rules before deployment.

## 2. Acceptance Scenarios (Single Command)
`python scripts/run_acceptance.py` executes and stores all 9 required scenarios so they appear on the dashboard:
1. Normal truck → `Low`
2. Hot engine, normal wheels → only engine rating rises
3. One hot wheel, normal engine → only wheel rating rises and specific wheel identified
4. One cold wheel after a braking zone → flagged
5. Rear-engine bus → rear engine region read
6. Engine zone hidden → `not_visible`, not normal
7. Overloaded vehicle with hot brake approaching a bridge → `High`
8. Thermal camera offline → `incomplete`, sensor fault shown
9. Same readings at `sharp_curve`, `bridge`, and `straight` → priority differs by hazard factor, underlying ratings do not

## 3. Open `TODO` Items (Do Not Invent Values)
- Exact Kolkata screening site GPS coordinates, speed limits, braking-zone distances, and hazard factors
- Validated thermal thresholds, emissivity values, ambient/speed band edges, `MAD` cutoffs, and `N_min`
- Validated risk weights, coverage threshold, and severe-finding overrides
- WIM calibration tolerances and vendor hardware specifications/pricing
- Authorised VAHAN / Sarathi API specifications (mocked via `VehicleRecordsProvider`)
- Training dataset curation, licensing review, and field ground-truth evaluation
- CERT-In empanelled security audit, DPDP Act 2023 legal review, and Ultralytics AGPL-3.0/Enterprise licence sign-off
- Cloud provider approval, MeitY empanelment, and data-residency confirmation
