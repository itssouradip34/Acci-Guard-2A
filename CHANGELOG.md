# Changelog

All notable changes to KRSIP (Acci-GUARD) are documented here following [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and Semantic Versioning (`MAJOR.MINOR.PATCH`).

## [Unreleased]

## [0.1.0] - 2026-12-23
### Added
- `PROJECT_SPEC.md`, `docs/{hardware,api-keys,security,evaluation,run-guide}.md`, and `.env.example`.
- Site configs (`bridge`, `sharp_curve`, `straight`), `vehicle_profiles.yaml`, `risk_rules.yaml`, `baselines.yaml`, `retention.yaml`.
- Separate radiometric float32 °C engine and wheel thermal ratings with visible-to-thermal homography, `not_visible` handling, L/R + axle comparison, and post-braking cold-wheel detection.
- Robust MAD baseline store (`MAD == 0` safe handling, `min_normal_samples`, confirmed-normal only).
- Transparent risk engine with coverage vs confidence separation, `incomplete` status, severe-finding overrides, hazard-factor priority scaling, and cross-site trend tracking.
- Ultralytics YOLO adapter with SHA-256 weight check, AGPL-3.0 notice, and `SIMULATED` stub fallback.
- Security layers: Argon2id, RFC 6238 TOTP MFA, JWT revocation, lockout, RBAC, HMAC-signed timestamped device ingest with nonce replay rejection, AES-256-GCM plate encryption + blind index, masked owner records, safe uploads, rate limiting, security headers, SHA-256 hash-chained audit log, and dev self-signed mTLS cert generator.
- Sober government officer dashboard using the Acci-GUARD logo palette (saffron `#F28C28`, deep blue `#0B2C66`, white `#FFFFFF`, restrained deep green `#157A3C`) with all 7 screens and `en`/`bn`/`hi` i18n keys.
- Single-command acceptance test runner (`scripts/run_acceptance.py`) and pytest suite.
- Local Docker Compose template and portable AWS Mumbai (`ap-south-1`) Terraform skeleton.
