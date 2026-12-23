"""Generate local self-signed CA + edge device mTLS certificates for development ONLY.

Production deployments must use official PKI CA-issued certificates stored in TPM 2.0 / HSM.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID


def main() -> None:
    out_dir = Path("certs/dev")
    out_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)

    ca_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "KRSIP-DEV-LOCAL-CA")])
    ca_cert = (
        x509.CertificateBuilder()
        .subject_name(ca_name)
        .issuer_name(ca_name)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=365))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(ca_key, hashes.SHA256())
    )

    dev_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    dev_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "CAM-BRG-TH-L1.local")])
    dev_cert = (
        x509.CertificateBuilder()
        .subject_name(dev_name)
        .issuer_name(ca_name)
        .public_key(dev_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=180))
        .sign(ca_key, hashes.SHA256())
    )

    (out_dir / "ca.crt").write_bytes(ca_cert.public_bytes(serialization.Encoding.PEM))
    (out_dir / "device.crt").write_bytes(dev_cert.public_bytes(serialization.Encoding.PEM))
    (out_dir / "device.key").write_bytes(dev_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    print(f"Generated self-signed dev mTLS certs in {out_dir.resolve()}")


if __name__ == "__main__":
    main()
