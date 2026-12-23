# Security Architecture & Pilot Readiness (`docs/security.md`)

> KRSIP is a prototype. **Do not claim legal or regulatory compliance.** Before any real pilot, complete an independent **CERT-In empanelled security audit** and a formal legal review under the **DPDP Act 2023** and applicable Motor Vehicles Act rules.

## Implemented & Tested Prototype Layers

| Layer | Controls Implemented | Test Coverage |
| --- | --- | --- |
| **1. Devices** | Per-device identity (`device_id` bound to `site_id`), HMAC-SHA256 signed & UTC-timestamped ingestion envelopes, nonce deduplication, replay-window rejection (`KRSIP_REPLAY_WINDOW_SECONDS`), local self-signed CA mTLS cert generation script | `tests/test_security.py` |
| **2. Network** | TLS-terminated reverse proxy config (`infra/docker-compose.yml`), PostgreSQL / Redis / MinIO bound only to internal Docker network (not publicly exposed), strict CORS allowlist | Config reviewed; infra templates |
| **3. Access** | Roles (`officer`, `supervisor`, `admin`), Argon2id password hashing, RFC 6238 TOTP MFA, short-lived JWT access tokens (`KRSIP_ACCESS_TOKEN_MINUTES`), server-side session revocation/expiry, failed-login account lockout (`KRSIP_MAX_LOGIN_ATTEMPTS` / `KRSIP_LOCKOUT_MINUTES`) | `tests/test_security.py`, `tests/test_api.py` |
| **4. Application** | Strict Pydantic v2 input validation, per-IP sliding-window rate limiting, safe file-upload validation (extension, size, magic-byte/content checks, no path traversal), security headers (`CSP`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `HSTS` in prod) | `tests/test_api.py`, `tests/test_security.py` |
| **5. Data** | Separate AES-256-GCM plate encryption + HMAC-SHA256 blind index with `key_id` tags, owner PII masking on officer API responses, configurable retention/deletion policy (`config/retention.yaml`), encrypted DB/S3 backup strategy in IaC | `tests/test_security.py` |
| **6. Audit** | Append-only, **SHA-256 hash-chained tamper-evident** audit log recording logins, failed logins, alert views, decisions, notes, and admin config changes; `/api/v1/audit/verify` checks chain integrity | `tests/test_security.py`, `tests/test_api.py` |
| **7. Supply Chain** | Pinned `requirements.txt` & `package.json`, hash-checked model weight loader (`verify_model_sha256` refuses unverified `.pt` files), Ultralytics AGPL-3.0 licence notice documented, CI secret/vuln scan commands (`gitleaks`, `pip-audit`, `npm audit`) | `tests/test_security.py` |

## Required Work Before Real Pilot (`TODO`)
1. **CERT-In empanelled security audit** (penetration test, red-team, config audit, API fuzzing).
2. **DPDP Act 2023 legal review** (lawful basis, purpose limitation, signage/notice, retention schedule, grievance officer, DPIA).
3. **Ultralytics YOLO licensing decision** (AGPL-3.0 open-source compliance vs paid Enterprise Licence).
4. **Hardware-backed secrets & PKI:** TPM 2.0 on edge boxes, official CA-issued mTLS certs, KMS envelope encryption, hardware-enforced backup immutability (S3 Object Lock).
5. **WAF, IDS/IPS, centralised SIEM** ingestion of audit chains, and signed container images (Cosign / SBOM).
