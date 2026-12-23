"""Relational storage (SQLite local / PostgreSQL prod via SQLAlchemy) + tamper-evident audit chain."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Integer,
    String,
    Text,
    create_engine,
    select,
)
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.contracts import AlertDecision, RiskAssessment, Role
from backend.security import (
    audit_signing_key,
    encrypt_plate,
    hash_password,
    plate_blind_index,
)


class Base(DeclarativeBase):
    pass


class UserRow(Base):
    __tablename__ = "users"
    username = Column(String(64), primary_key=True)
    password_hash = Column(Text, nullable=False)
    role = Column(String(24), nullable=False)
    totp_secret = Column(String(64), nullable=False)
    failed_attempts = Column(Integer, default=0, nullable=False)
    locked_until_utc = Column(DateTime(timezone=True), nullable=True)


class AlertRow(Base):
    __tablename__ = "alerts"
    pass_id = Column(String(64), primary_key=True)
    site_id = Column(String(32), index=True, nullable=False)
    site_type = Column(String(24), nullable=False)
    risk_band = Column(String(16), index=True, nullable=False)
    alert_priority = Column(Integer, nullable=True)
    plate_ciphertext_b64 = Column(Text, nullable=False)
    plate_nonce_b64 = Column(Text, nullable=False)
    plate_key_id = Column(String(32), nullable=False)
    plate_blind_idx = Column(String(64), index=True, nullable=False)
    decision = Column(String(16), default="pending", nullable=False)
    is_simulated = Column(Boolean, default=True, nullable=False)
    captured_at_utc = Column(DateTime(timezone=True), nullable=False)
    payload_json = Column(Text, nullable=False)


class AuditLogRow(Base):
    __tablename__ = "audit_log"
    id = Column(Integer, primary_key=True, autoincrement=True)
    ts_utc = Column(String(40), nullable=False)
    actor = Column(String(64), nullable=False)
    role = Column(String(24), nullable=False)
    action = Column(String(64), nullable=False)
    target = Column(String(128), nullable=False)
    detail_json = Column(Text, nullable=False)
    prev_hash = Column(String(64), nullable=False)
    entry_hash = Column(String(64), nullable=False)


def _compute_audit_hash(
    ts_utc: str,
    actor: str,
    role: str,
    action: str,
    target: str,
    detail_json: str,
    prev_hash: str,
) -> str:
    msg = f"{ts_utc}|{actor}|{role}|{action}|{target}|{detail_json}|{prev_hash}".encode("utf-8")
    return hmac.new(audit_signing_key(), msg, hashlib.sha256).hexdigest()


class KrsipStore:
    def __init__(self, database_url: Optional[str] = None) -> None:
        url = database_url or os.getenv("DATABASE_URL", "sqlite:///./data/krsip_dev.db")
        if url.startswith("sqlite:///"):
            db_path = Path(url.replace("sqlite:///", "", 1))
            if str(db_path) != ":memory:":
                db_path.parent.mkdir(parents=True, exist_ok=True)
            self.engine = create_engine(url, connect_args={"check_same_thread": False})
        else:
            self.engine = create_engine(url, pool_pre_ping=True)
        Base.metadata.create_all(self.engine)
        self.SessionLocal = sessionmaker(bind=self.engine, expire_on_commit=False)
        self._seed_demo_users()

    def _seed_demo_users(self) -> None:
        # Fixed development-only TOTP base32 secrets (32 chars) for reproducible local testing
        defaults = [
            ("officer_kol_01", "AcciOfficer@2026!", "officer", "JBSWY3DPEHPK3PXP"),
            ("supervisor_hq", "AcciSuper@2026!", "supervisor", "KRSXG5CTMVRXEZLU"),
            ("admin_sys", "AcciAdmin@2026!", "admin", "MFRGGZDFMZTWQ2LK"),
        ]
        with self.SessionLocal() as s:
            for uname, pw, role, totp in defaults:
                if s.get(UserRow, uname) is None:
                    s.add(UserRow(username=uname, password_hash=hash_password(pw), role=role, totp_secret=totp, failed_attempts=0))
            s.commit()

    def get_user(self, username: str) -> Optional[UserRow]:
        with self.SessionLocal() as s:
            return s.get(UserRow, username)

    def record_login_failure(self, username: str, max_attempts: int = 5, lockout_minutes: int = 15) -> None:
        with self.SessionLocal() as s:
            user = s.get(UserRow, username)
            if not user:
                return
            user.failed_attempts = (user.failed_attempts or 0) + 1
            if user.failed_attempts >= max_attempts:
                user.locked_until_utc = datetime.now(timezone.utc) + timedelta(minutes=lockout_minutes)
            s.commit()

    def reset_login_failures(self, username: str) -> None:
        with self.SessionLocal() as s:
            user = s.get(UserRow, username)
            if not user:
                return
            user.failed_attempts = 0
            user.locked_until_utc = None
            s.commit()

    def save_assessment(self, assessment: RiskAssessment) -> None:
        ct, nonce, kid = encrypt_plate(assessment.plate_display)
        bidx = plate_blind_index(assessment.plate_display)
        row = AlertRow(
            pass_id=assessment.pass_id,
            site_id=assessment.site_id,
            site_type=assessment.site_type,
            risk_band=assessment.risk_band,
            alert_priority=int(round(assessment.alert_priority)) if assessment.alert_priority is not None else None,
            plate_ciphertext_b64=ct,
            plate_nonce_b64=nonce,
            plate_key_id=kid,
            plate_blind_idx=bidx,
            decision=assessment.decision,
            is_simulated=assessment.is_simulated,
            captured_at_utc=assessment.captured_at_utc,
            payload_json=assessment.model_dump_json(),
        )
        with self.SessionLocal() as s:
            existing = s.get(AlertRow, assessment.pass_id)
            if existing is not None:
                s.delete(existing)
                s.flush()
            s.add(row)
            s.commit()

    def clear_simulated_alerts(self) -> None:
        with self.SessionLocal() as s:
            rows = s.scalars(select(AlertRow).where(AlertRow.is_simulated.is_(True))).all()
            for r in rows:
                s.delete(r)
            s.commit()

    def list_assessments(
        self,
        *,
        site_id: Optional[str] = None,
        site_type: Optional[str] = None,
        risk_band: Optional[str] = None,
    ) -> List[RiskAssessment]:
        with self.SessionLocal() as s:
            stmt = select(AlertRow)
            if site_id:
                stmt = stmt.where(AlertRow.site_id == site_id)
            if site_type:
                stmt = stmt.where(AlertRow.site_type == site_type)
            if risk_band:
                stmt = stmt.where(AlertRow.risk_band == risk_band)
            rows = s.scalars(stmt).all()
        items = [RiskAssessment.model_validate_json(r.payload_json) for r in rows]
        items.sort(key=lambda a: (a.alert_priority if a.alert_priority is not None else -1, a.captured_at_utc.timestamp()), reverse=True)
        return items

    def get_assessment(self, pass_id: str) -> Optional[RiskAssessment]:
        with self.SessionLocal() as s:
            row = s.get(AlertRow, pass_id)
            if not row:
                return None
            return RiskAssessment.model_validate_json(row.payload_json)

    def update_decision(
        self,
        pass_id: str,
        *,
        decision: Optional[AlertDecision] = None,
        note_text: Optional[str] = None,
        actor: str,
    ) -> Optional[RiskAssessment]:
        with self.SessionLocal() as s:
            row = s.get(AlertRow, pass_id)
            if not row:
                return None
            assessment = RiskAssessment.model_validate_json(row.payload_json)
            if decision is not None:
                assessment.decision = decision
                row.decision = decision
            if note_text:
                assessment.notes.append({
                    "actor": actor,
                    "ts_utc": datetime.now(timezone.utc).isoformat(),
                    "text": note_text.strip()[:500],
                })
            row.payload_json = assessment.model_dump_json()
            s.commit()
            return assessment

    def get_last_wheel_temp_for_plate(self, plate_display: str, exclude_pass_id: str) -> Optional[Dict[str, object]]:
        bidx = plate_blind_index(plate_display)
        with self.SessionLocal() as s:
            rows = s.scalars(select(AlertRow).where(AlertRow.plate_blind_idx == bidx)).all()
        candidates = [
            RiskAssessment.model_validate_json(r.payload_json)
            for r in rows
            if r.pass_id != exclude_pass_id
        ]
        candidates = [c for c in candidates if c.wheel_rating.worst_wheel_temp_c is not None]
        if not candidates:
            return None
        candidates.sort(key=lambda c: c.captured_at_utc, reverse=True)
        latest = candidates[0]
        return {"site_id": latest.site_id, "temp_c": latest.wheel_rating.worst_wheel_temp_c}

    # --- Append-only hash-chained audit log ---
    def append_audit(self, actor: str, role: str, action: str, target: str, detail: Dict[str, object]) -> None:
        ts_utc = datetime.now(timezone.utc).isoformat()
        detail_json = json.dumps(detail, sort_keys=True)
        with self.SessionLocal() as s:
            last = s.scalars(select(AuditLogRow).order_by(AuditLogRow.id.desc()).limit(1)).first()
            prev_hash = last.entry_hash if last else "GENESIS"
            entry_hash = _compute_audit_hash(ts_utc, actor, role, action, target, detail_json, prev_hash)
            s.add(
                AuditLogRow(
                    ts_utc=ts_utc,
                    actor=actor,
                    role=role,
                    action=action,
                    target=target,
                    detail_json=detail_json,
                    prev_hash=prev_hash,
                    entry_hash=entry_hash,
                )
            )
            s.commit()

    def list_audit(self, limit: int = 200) -> List[Dict[str, object]]:
        with self.SessionLocal() as s:
            rows = s.scalars(select(AuditLogRow).order_by(AuditLogRow.id.desc()).limit(limit)).all()
        return [
            {
                "id": r.id,
                "ts_utc": r.ts_utc,
                "actor": r.actor,
                "role": r.role,
                "action": r.action,
                "target": r.target,
                "detail": json.loads(r.detail_json),
                "prev_hash": r.prev_hash[:16] + "...",
                "entry_hash": r.entry_hash[:16] + "...",
            }
            for r in rows
        ]

    def verify_audit_chain(self) -> Tuple[bool, int, str]:
        with self.SessionLocal() as s:
            rows = s.scalars(select(AuditLogRow).order_by(AuditLogRow.id.asc())).all()
        expected_prev = "GENESIS"
        for r in rows:
            if r.prev_hash != expected_prev:
                return False, r.id, f"Chain break at id={r.id}: prev_hash mismatch"
            recomputed = _compute_audit_hash(r.ts_utc, r.actor, r.role, r.action, r.target, r.detail_json, r.prev_hash)
            if not hmac.compare_digest(recomputed, r.entry_hash):
                return False, r.id, f"Tamper detected at id={r.id}: entry_hash mismatch"
            expected_prev = r.entry_hash
        return True, len(rows), "Audit chain intact"
