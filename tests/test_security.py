"""Security tests: device replay rejection, MFA/RBAC, safe uploads, audit tamper-evidence, model hash check."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from backend.api.main import app, store
from backend.security import (
    generate_totp_code,
    sign_device_payload,
    validate_safe_upload,
    verify_device_signature,
)
from backend.yolo_adapter import compute_sha256, verify_model_sha256


def test_device_signature_and_replay_rejection() -> None:
    body = b'{"pass_id":"P1"}'
    ts = datetime.now(timezone.utc).isoformat()
    sig = sign_device_payload("DEV-1", ts, "nonce-abc-1", body)
    ok, _ = verify_device_signature("DEV-1", ts, "nonce-abc-1", body, sig)
    assert ok is True
    # Replay same nonce -> rejected
    ok2, reason2 = verify_device_signature("DEV-1", ts, "nonce-abc-1", body, sig)
    assert ok2 is False and "Replay" in reason2
    # Stale timestamp -> rejected
    old_ts = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
    old_sig = sign_device_payload("DEV-1", old_ts, "nonce-old", body)
    ok3, reason3 = verify_device_signature("DEV-1", old_ts, "nonce-old", body, old_sig)
    assert ok3 is False and "window" in reason3


def test_safe_upload_validation() -> None:
    assert validate_safe_upload("../evil.png", b"\x89PNG\r\n\x1a\n123")[0] is False
    assert validate_safe_upload("shell.exe", b"MZ123")[0] is False
    assert validate_safe_upload("fake.png", b"NOTPNG")[0] is False
    assert validate_safe_upload("ok.png", b"\x89PNG\r\n\x1a\n1234")[0] is True


def test_model_sha256_verification(tmp_path: Path) -> None:
    f = tmp_path / "dummy.pt"
    f.write_bytes(b"weights-content")
    digest = compute_sha256(f)
    assert verify_model_sha256(f, digest) is True
    assert verify_model_sha256(f, "0" * 64) is False
    assert verify_model_sha256(f, "TODO_SET_VERIFIED_SHA256") is False


def test_api_mfa_rbac_headers_and_audit_chain() -> None:
    client = TestClient(app)
    res_unauth = client.get("/api/v1/alerts")
    assert res_unauth.status_code == 401
    assert res_unauth.headers.get("X-Content-Type-Options") == "nosniff"
    assert res_unauth.headers.get("X-Frame-Options") == "DENY"

    # Officer login with valid TOTP (reset any prior dev lockout state first)
    store.reset_login_failures("officer_kol_01")
    store.reset_login_failures("admin_sys")
    officer_row = store.get_user("officer_kol_01")
    assert officer_row is not None
    code = generate_totp_code(officer_row.totp_secret)
    r_login = client.post("/api/v1/auth/login", json={"username": "officer_kol_01", "password": "AcciOfficer@2026!", "totp_code": code})
    assert r_login.status_code == 200
    tok = r_login.json()["access_token"]

    # Officer cannot access audit or admin config
    assert client.get("/api/v1/audit", headers={"Authorization": f"Bearer {tok}"}).status_code == 403
    assert client.get("/api/v1/admin/config", headers={"Authorization": f"Bearer {tok}"}).status_code == 403

    # Admin login can read audit and verify chain intact
    admin_row = store.get_user("admin_sys")
    assert admin_row is not None
    acode = generate_totp_code(admin_row.totp_secret)
    r_admin = client.post("/api/v1/auth/login", json={"username": "admin_sys", "password": "AcciAdmin@2026!", "totp_code": acode})
    assert r_admin.status_code == 200
    atok = r_admin.json()["access_token"]
    r_aud = client.get("/api/v1/audit", headers={"Authorization": f"Bearer {atok}"})
    assert r_aud.status_code == 200
    assert r_aud.json()["integrity_valid"] is True
