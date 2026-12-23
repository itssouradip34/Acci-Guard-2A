# API Keys, Cloud Credentials & Secrets (`docs/api-keys.md`)

> Put keys **only** in `.env` (gitignored) or a secrets manager (e.g. AWS Secrets Manager / KMS). **Never** paste keys in chat, source code, or Git.
> The local prototype runs completely with **no paid API keys**.

| Credential | Purpose | Who issues it | Needed for prototype? |
| --- | --- | --- | --- |
| Local DB (`DATABASE_URL`), Redis, MinIO, JWT/AES/HMAC/audit signing keys | Local storage, queue, token signing, plate encryption, blind index, audit chain | Generated locally (`.env`) | **Yes** (generated locally; auto-ephemeral dev defaults if unset in `development` mode) |
| Map tile provider key (`VITE_MAP_TILE_API_KEY`) | Styled basemap tiles in MapLibre | MapTiler / OSM-compatible provider | **Optional** (offline Kolkata schematic vector/grid works with no key) |
| Cloud access (role-based IAM, **never** root keys) | Deploy API, workers, IaC in `ap-south-1` | Department AWS account admin (IAM Role / SSO) | **Only at deployment** |
| Cloud storage (S3), managed DB (RDS PostgreSQL), KMS access | Encrypted evidence storage, relational store, envelope encryption | AWS IAM / KMS | **Only at deployment** |
| SMS or email gateway credentials | Officer alert notifications | Approved NIC / govt-empanelled gateway (`TODO`) | **Later** |
| VAHAN and Sarathi API access | Official vehicle registration, fitness, PUC, insurance, permitted GVW | MoRTH / NIC (requires written government authorisation) | **Later** (mock `VehicleRecordsProvider` used now) |
| Edge device mTLS certificates | Mutual TLS device identity & payload signing | Local self-signed CA now (`scripts/generate_dev_certs.py`); official PKI CA later | **Self-signed now, official later** |

## Cloud Proposal — AWS Mumbai (`ap-south-1`)
- Portable Terraform skeleton is provided under [`infra/terraform/`](../infra/terraform/main.tf) (no cloud resources are created automatically).
- Before provisioning any cloud resource or issuing keys, the department must confirm:
  1. Cloud provider choice (AWS Mumbai `ap-south-1` vs NIC / MeghRaj government cloud).
  2. MeitY empanelment status for the chosen cloud service provider.
  3. Data-residency and backup-region requirements (keep all personal/vehicle data within India).
  4. Whether to use Ultralytics Enterprise Licence or publish KRSIP under AGPL-3.0.
