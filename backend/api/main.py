"""FastAPI application for KRSIP (Acci-GUARD) with RBAC, MFA, audit chain, and security headers."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

from backend.baselines import BaselineStore
from backend.config_loader import (
    load_all_sites,
    load_baseline_config,
    load_retention_config,
    load_risk_rules,
    load_vehicle_profiles,
    save_risk_rules,
)
from backend.contracts import AlertDecision, PassPayload, SensorHealthItem
from backend.evidence_render import render_thermal_evidence, render_visible_evidence
from backend.records_provider import MockVehicleRecordsProvider
from backend.risk_engine import assess_pass
from backend.security import (
    RateLimiter,
    decode_access_token,
    generate_totp_code,
    is_dev_mode,
    issue_access_token,
    revoke_token,
    validate_safe_upload,
    verify_device_signature,
    verify_password,
    verify_totp_code,
)
from backend.storage import KrsipStore
from backend.yolo_adapter import UltralyticsYoloAdapter

app = FastAPI(
    title="KRSIP — Acci-GUARD API",
    version="0.1.0",
    description="Flag-and-refer heavy-vehicle safety screening prototype (SIMULATED data).",
)

allowed_origins = os.getenv("CORS_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in allowed_origins if o.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Authorization", "Content-Type", "X-Device-Id", "X-Timestamp-Utc", "X-Nonce", "X-Device-Signature"],
)

store = KrsipStore()
baselines = BaselineStore()
baselines.seed_synthetic_normals(list(load_all_sites().keys()))
records_provider = MockVehicleRecordsProvider()
yolo_adapter = UltralyticsYoloAdapter()
rate_limiter = RateLimiter(max_requests=int(os.getenv("KRSIP_RATE_LIMIT_PER_MINUTE", "120")))


@app.middleware("http")
async def security_headers_and_rate_limit(request: Request, call_next: Any) -> Response:
    client_ip = request.client.host if request.client else "unknown"
    if not rate_limiter.allow(client_ip):
        return Response(content='{"detail":"Rate limit exceeded"}', status_code=429, media_type="application/json")
    response: Response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data: https:; frame-ancestors 'none'"
    if not is_dev_mode():
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    return response


# --- Auth & RBAC ---
def get_current_user(authorization: Optional[str] = Header(default=None)) -> Dict[str, str]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = authorization[7:].strip()
    try:
        payload = decode_access_token(token)
        return {"username": str(payload["sub"]), "role": str(payload["role"]), "jti": str(payload["jti"])}
    except Exception as exc:
        raise HTTPException(status_code=401, detail=f"Invalid or expired token: {exc}")


def require_roles(*roles: str) -> Any:
    def _dep(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, str]:
        if user["role"] not in roles:
            raise HTTPException(status_code=403, detail="Insufficient role permission")
        return user
    return _dep


class LoginRequest(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=6, max_length=128)
    totp_code: str = Field(min_length=6, max_length=6)


class DecisionRequest(BaseModel):
    decision: Optional[AlertDecision] = None
    note: Optional[str] = Field(default=None, max_length=500)


@app.get("/api/v1/health")
def health() -> Dict[str, object]:
    return {
        "status": "ok",
        "data_mode": "SIMULATED",
        "requires_human_review": True,
        "yolo": yolo_adapter.metadata(),
    }


@app.get("/api/v1/auth/dev-totp/{username}")
def dev_totp_helper(username: str) -> Dict[str, object]:
    """Development-mode helper ONLY. Disabled completely when APP_ENV=production."""
    if not is_dev_mode():
        raise HTTPException(status_code=404, detail="Not available in production")
    user = store.get_user(username)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {"username": username, "dev_only_totp": generate_totp_code(user.totp_secret), "warning": "DEV-ONLY helper"}


@app.post("/api/v1/auth/login")
def login(req: LoginRequest) -> Dict[str, object]:
    user = store.get_user(req.username)
    now = datetime.now(timezone.utc)
    if user and user.locked_until_utc is not None:
        locked = user.locked_until_utc
        if locked.tzinfo is None:
            locked = locked.replace(tzinfo=timezone.utc)
        if locked > now:
            store.append_audit(req.username, user.role, "login_blocked_locked", req.username, {})
            raise HTTPException(status_code=423, detail="Account temporarily locked due to repeated failed attempts")
    if not user or not verify_password(user.password_hash, req.password):
        store.record_login_failure(
            req.username,
            max_attempts=int(os.getenv("KRSIP_MAX_LOGIN_ATTEMPTS", "5")),
            lockout_minutes=int(os.getenv("KRSIP_LOCKOUT_MINUTES", "15")),
        )
        store.append_audit(req.username, user.role if user else "unknown", "login_failed", req.username, {"reason": "bad_credentials"})
        raise HTTPException(status_code=401, detail="Invalid username or password")
    if os.getenv("KRSIP_REQUIRE_MFA", "true").lower() == "true":
        if not verify_totp_code(user.totp_secret, req.totp_code):
            store.record_login_failure(req.username)
            store.append_audit(req.username, user.role, "login_failed", req.username, {"reason": "bad_mfa"})
            raise HTTPException(status_code=401, detail="Invalid MFA (TOTP) code")
    store.reset_login_failures(req.username)
    token, _jti, exp = issue_access_token(user.username, user.role)
    store.append_audit(user.username, user.role, "login_success", user.username, {"mfa": True})
    return {"access_token": token, "expires_at_utc": exp.isoformat(), "username": user.username, "role": user.role}


@app.post("/api/v1/auth/logout")
def logout(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, str]:
    revoke_token(user["jti"])
    store.append_audit(user["username"], user["role"], "logout", user["username"], {})
    return {"status": "logged_out"}


# --- Signed device ingestion (replay-protected) ---
@app.post("/api/v1/ingest/pass")
async def ingest_pass(
    request: Request,
    x_device_id: str = Header(default=""),
    x_timestamp_utc: str = Header(default=""),
    x_nonce: str = Header(default=""),
    x_device_signature: str = Header(default=""),
) -> Dict[str, object]:
    raw_body = await request.body()
    ok, reason = verify_device_signature(x_device_id, x_timestamp_utc, x_nonce, raw_body, x_device_signature)
    if not ok:
        store.append_audit(x_device_id or "unknown_device", "device", "ingest_rejected", x_device_id or "unknown", {"reason": reason})
        raise HTTPException(status_code=401, detail=reason)
    payload = PassPayload.model_validate_json(raw_body)
    prev = store.get_last_wheel_temp_for_plate(payload.plate_raw, payload.pass_id)
    assessment = assess_pass(payload, baselines=baselines, records_provider=records_provider, previous_temp_record=prev)
    store.save_assessment(assessment)
    store.append_audit(x_device_id, "device", "pass_ingested", payload.pass_id, {"site_id": payload.site_id, "risk_band": assessment.risk_band})
    return assessment.model_dump(mode="json")


# --- Alert queue & detail ---
@app.get("/api/v1/alerts")
def list_alerts(
    site_id: Optional[str] = None,
    site_type: Optional[str] = None,
    risk_band: Optional[str] = None,
    user: Dict[str, str] = Depends(get_current_user),
) -> List[Dict[str, object]]:
    items = store.list_assessments(site_id=site_id, site_type=site_type, risk_band=risk_band)
    return [a.model_dump(mode="json") for a in items]


@app.get("/api/v1/alerts/{pass_id}")
def get_alert(pass_id: str, user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, object]:
    item = store.get_assessment(pass_id)
    if not item:
        raise HTTPException(status_code=404, detail="Alert not found")
    store.append_audit(user["username"], user["role"], "alert_viewed", pass_id, {})
    return item.model_dump(mode="json")


@app.post("/api/v1/alerts/{pass_id}/decision")
def decide_alert(
    pass_id: str,
    req: DecisionRequest,
    user: Dict[str, str] = Depends(require_roles("officer", "supervisor", "admin")),
) -> Dict[str, object]:
    updated = store.update_decision(pass_id, decision=req.decision, note_text=req.note, actor=user["username"])
    if not updated:
        raise HTTPException(status_code=404, detail="Alert not found")
    store.append_audit(
        user["username"],
        user["role"],
        "alert_decision",
        pass_id,
        {"decision": req.decision, "note_added": bool(req.note)},
    )
    return updated.model_dump(mode="json")


@app.get("/api/v1/evidence/{pass_id}/visible.png")
def visible_evidence(pass_id: str) -> Response:
    item = store.get_assessment(pass_id)
    if not item:
        raise HTTPException(status_code=404, detail="Evidence not found")
    return Response(content=render_visible_evidence(item), media_type="image/png")


@app.get("/api/v1/evidence/{pass_id}/thermal.png")
def thermal_evidence(pass_id: str) -> Response:
    item = store.get_assessment(pass_id)
    if not item:
        raise HTTPException(status_code=404, detail="Evidence not found")
    return Response(content=render_thermal_evidence(item), media_type="image/png")


@app.post("/api/v1/evidence/upload")
async def upload_evidence(
    file: UploadFile = File(...),
    user: Dict[str, str] = Depends(require_roles("officer", "supervisor", "admin")),
) -> Dict[str, object]:
    content = await file.read()
    ok, msg = validate_safe_upload(file.filename or "", content)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    store.append_audit(user["username"], user["role"], "evidence_uploaded", file.filename or "", {"bytes": len(content)})
    return {"accepted": True, "filename": file.filename, "bytes": len(content)}


# --- Sites & sensor health ---
@app.get("/api/v1/sites")
def list_sites(user: Dict[str, str] = Depends(get_current_user)) -> List[Dict[str, object]]:
    sites = load_all_sites()
    alerts = store.list_assessments()
    out: List[Dict[str, object]] = []
    for sid, cfg in sites.items():
        site_alerts = [a for a in alerts if a.site_id == sid]
        out.append({
            **cfg,
            "alert_count": len(site_alerts),
            "high_count": sum(1 for a in site_alerts if a.risk_band == "High"),
            "incomplete_count": sum(1 for a in site_alerts if a.risk_band == "incomplete"),
        })
    return out


@app.get("/api/v1/sensors/health")
def sensor_health(user: Dict[str, str] = Depends(get_current_user)) -> List[Dict[str, object]]:
    now = datetime.now(timezone.utc)
    alerts = store.list_assessments()
    offline_sites = {a.site_id for a in alerts if any("Thermal camera offline" in f for f in a.sensor_faults)}
    items: List[SensorHealthItem] = []
    for sid, cfg in load_all_sites().items():
        for cam in cfg.get("cameras", []):
            is_th_fault = (sid in offline_sites) and str(cam["role"]).startswith("thermal_")
            items.append(SensorHealthItem(
                device_id=cam["device_id"],
                site_id=sid,
                role=cam["role"],
                status="offline" if is_th_fault else "online",
                monitoring_only=bool(cam.get("monitoring_only", False)),
                last_heartbeat_utc=now,
                message="Fault reported in acceptance scenario (SIMULATED)" if is_th_fault else "Heartbeat OK (SIMULATED)",
                is_simulated=True,
            ))
        for sns in cfg.get("sensors", []):
            is_stub = str(sns["role"]).endswith("_stub")
            items.append(SensorHealthItem(
                device_id=sns["device_id"],
                site_id=sid,
                role=sns["role"],
                status="stub" if is_stub else "online",
                last_heartbeat_utc=now,
                message="Interface stub for later phase" if is_stub else "Heartbeat OK (SIMULATED)",
                is_simulated=True,
            ))
    return [i.model_dump(mode="json") for i in items]


# --- Audit log ---
@app.get("/api/v1/audit")
def get_audit(user: Dict[str, str] = Depends(require_roles("supervisor", "admin"))) -> Dict[str, object]:
    valid, count, msg = store.verify_audit_chain()
    return {"integrity_valid": valid, "checked_entries": count, "integrity_message": msg, "entries": store.list_audit()}


# --- Admin configuration ---
@app.get("/api/v1/admin/config")
def get_admin_config(user: Dict[str, str] = Depends(require_roles("supervisor", "admin"))) -> Dict[str, object]:
    return {
        "risk_rules": load_risk_rules(),
        "baselines": load_baseline_config(),
        "retention": load_retention_config(),
        "vehicle_profiles": [p.model_dump() for p in load_vehicle_profiles()],
        "yolo": yolo_adapter.metadata(),
    }


@app.put("/api/v1/admin/config/risk-rules")
def update_risk_rules(new_rules: Dict[str, Any], user: Dict[str, str] = Depends(require_roles("admin"))) -> Dict[str, object]:
    save_risk_rules(new_rules)
    store.append_audit(user["username"], user["role"], "config_updated", "risk_rules.yaml", {"keys": list(new_rules.keys())})
    return {"status": "updated", "risk_rules": new_rules}


from backend.api.live import router as live_router  # noqa: E402

app.include_router(live_router, dependencies=[Depends(get_current_user)])


from backend.api.traffic import router as traffic_router  # noqa: E402

app.include_router(traffic_router, dependencies=[Depends(get_current_user)])
