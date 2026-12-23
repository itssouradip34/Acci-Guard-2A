"""Security primitives for KRSIP.

- Argon2id password hashing
- RFC 6238 TOTP MFA (pure stdlib; zero external dependency)
- JWT access tokens with expiry & revocation list
- Failed-login account lockout
- AES-256-GCM plate encryption + HMAC-SHA256 blind index
- Signed, timestamped device payload verification with nonce replay rejection
- Sliding-window per-IP rate limiting
- Safe upload validation (extension, size, magic bytes)
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import struct
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Deque, Dict, Optional, Set, Tuple

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ph = PasswordHasher()


def _get_b64_key(env_name: str, dev_seed: str) -> bytes:
    raw = os.getenv(env_name, "")
    if raw and not raw.startswith("CHANGE_ME"):
        try:
            decoded = base64.b64decode(raw)
            if len(decoded) >= 32:
                return decoded[:32]
        except Exception:
            pass
    if os.getenv("APP_ENV", "development").lower() == "production":
        raise RuntimeError(f"Missing required production secret: {env_name}")
    return hashlib.sha256(f"krsip-dev-only:{dev_seed}".encode("utf-8")).digest()


def is_dev_mode() -> bool:
    return os.getenv("APP_ENV", "development").lower() != "production"


def hash_password(password: str) -> str:
    return ph.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return ph.verify(password_hash, password)
    except VerifyMismatchError:
        return False


# --- RFC 6238 TOTP MFA ---
def generate_totp_code(secret_b32: str, *, for_time: Optional[int] = None, step: int = 30, digits: int = 6) -> str:
    t = int(for_time if for_time is not None else time.time())
    counter = t // step
    key = base64.b32decode(secret_b32.upper() + "=" * ((8 - len(secret_b32) % 8) % 8))
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = (struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF) % (10 ** digits)
    return str(code_int).zfill(digits)


def verify_totp_code(secret_b32: str, code: str, *, window: int = 1, step: int = 30) -> bool:
    cleaned = (code or "").strip()
    if len(cleaned) != 6 or not cleaned.isdigit():
        return False
    now = int(time.time())
    for delta in range(-window, window + 1):
        expected = generate_totp_code(secret_b32, for_time=now + delta * step, step=step)
        if hmac.compare_digest(expected, cleaned):
            return True
    return False


# --- JWT + Revocation ---
_REVOKED_JTIS: Set[str] = set()


def issue_access_token(username: str, role: str) -> Tuple[str, str, datetime]:
    secret = _get_b64_key("KRSIP_JWT_SECRET", "jwt")
    minutes = int(os.getenv("KRSIP_ACCESS_TOKEN_MINUTES", "30"))
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=minutes)
    jti = base64.urlsafe_b64encode(os.urandom(12)).decode("ascii").rstrip("=")
    token = jwt.encode({"sub": username, "role": role, "jti": jti, "iat": now, "exp": exp}, secret, algorithm="HS256")
    return token, jti, exp


def decode_access_token(token: str) -> Dict[str, object]:
    secret = _get_b64_key("KRSIP_JWT_SECRET", "jwt")
    payload = jwt.decode(token, secret, algorithms=["HS256"])
    if str(payload.get("jti", "")) in _REVOKED_JTIS:
        raise ValueError("Token has been revoked")
    return payload


def revoke_token(jti: str) -> None:
    _REVOKED_JTIS.add(jti)


# --- Plate encryption (AES-256-GCM) + blind index (HMAC-SHA256) ---
def encrypt_plate(plate: str) -> Tuple[str, str, str]:
    key = _get_b64_key("KRSIP_PLATE_ENCRYPTION_KEY", "plate-enc")
    kid = os.getenv("KRSIP_PLATE_ENCRYPTION_KEY_ID", "plate-enc-v1")
    nonce = os.urandom(12)
    ct = AESGCM(key).encrypt(nonce, plate.encode("utf-8"), kid.encode("utf-8"))
    return base64.b64encode(ct).decode("ascii"), base64.b64encode(nonce).decode("ascii"), kid


def plate_blind_index(plate: str) -> str:
    key = _get_b64_key("KRSIP_PLATE_HMAC_KEY", "plate-hmac")
    norm = "".join(ch for ch in plate.upper() if ch.isalnum()) or "UNREADABLE"
    return hmac.new(key, norm.encode("utf-8"), hashlib.sha256).hexdigest()


# --- Signed, timestamped device payloads + replay rejection ---
_SEEN_NONCES: Dict[str, float] = {}


def sign_device_payload(device_id: str, timestamp_iso: str, nonce: str, body_bytes: bytes) -> str:
    secret = _get_b64_key("KRSIP_DEVICE_SHARED_SECRET", "device-hmac")
    msg = f"{device_id}|{timestamp_iso}|{nonce}|".encode("utf-8") + body_bytes
    return hmac.new(secret, msg, hashlib.sha256).hexdigest()


def verify_device_signature(
    device_id: str,
    timestamp_iso: str,
    nonce: str,
    body_bytes: bytes,
    signature_hex: str,
    *,
    max_skew_seconds: Optional[int] = None,
) -> Tuple[bool, str]:
    if not device_id or not timestamp_iso or not nonce or not signature_hex:
        return False, "Missing device auth header(s)"
    skew = max_skew_seconds if max_skew_seconds is not None else int(os.getenv("KRSIP_REPLAY_WINDOW_SECONDS", "120"))
    try:
        ts = datetime.fromisoformat(timestamp_iso.replace("Z", "+00:00"))
        if ts.tzinfo is None:
            return False, "Timestamp must include timezone (UTC)"
    except ValueError:
        return False, "Invalid ISO-8601 timestamp"
    age = abs((datetime.now(timezone.utc) - ts).total_seconds())
    if age > skew:
        return False, f"Timestamp outside replay window ({age:.0f}s > {skew}s)"
    now_epoch = time.time()
    # Prune expired nonces
    expired = [k for k, exp in _SEEN_NONCES.items() if exp < now_epoch]
    for k in expired:
        _SEEN_NONCES.pop(k, None)
    nonce_key = f"{device_id}:{nonce}"
    if nonce_key in _SEEN_NONCES:
        return False, "Replay detected: nonce already used"
    expected = sign_device_payload(device_id, timestamp_iso, nonce, body_bytes)
    if not hmac.compare_digest(expected, signature_hex.strip().lower()):
        return False, "Invalid device HMAC signature"
    _SEEN_NONCES[nonce_key] = now_epoch + skew
    return True, "ok"


# --- Rate limiter ---
@dataclass
class RateLimiter:
    max_requests: int = 120
    window_seconds: int = 60

    def __post_init__(self) -> None:
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.time()
        q = self._hits[key]
        while q and (now - q[0]) > self.window_seconds:
            q.popleft()
        if len(q) >= self.max_requests:
            return False
        q.append(now)
        return True


# --- Safe upload validator ---
_ALLOWED_EXT = {".png", ".jpg", ".jpeg", ".npy"}
_MAGIC_PREFIXES = {
    ".png": b"\x89PNG\r\n\x1a\n",
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
    ".npy": b"\x93NUMPY",
}


def validate_safe_upload(filename: str, content: bytes, *, max_bytes: int = 5 * 1024 * 1024) -> Tuple[bool, str]:
    safe_name = Path(filename or "").name
    if not safe_name or safe_name != filename:
        return False, "Path traversal or invalid filename rejected"
    ext = Path(safe_name).suffix.lower()
    if ext not in _ALLOWED_EXT:
        return False, f"Unsupported extension '{ext}'"
    if len(content) == 0 or len(content) > max_bytes:
        return False, f"File size out of bounds (max {max_bytes} bytes)"
    if not content.startswith(_MAGIC_PREFIXES[ext]):
        return False, f"File content magic bytes do not match {ext}"
    return True, "ok"


def audit_signing_key() -> bytes:
    return _get_b64_key("KRSIP_AUDIT_SIGNING_KEY", "audit-chain")
