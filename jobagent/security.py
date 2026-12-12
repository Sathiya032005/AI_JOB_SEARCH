"""Encryption helpers. Passwords and OTPs are never persisted; only encrypted
browser session state (cookies/localStorage) is stored, isolated per user+platform."""
import json
import re

from cryptography.fernet import Fernet, InvalidToken

from .config import settings

_SECRET_PATTERNS = [
    re.compile(r"(?i)(password|passwd|otp|token|cookie|authorization|secret)(\"?\s*[:=]\s*)(\"[^\"]*\"|\S+)"),
]


def _fernet(key: str | None = None) -> Fernet:
    key = key or settings.encryption_key
    if not key:
        raise RuntimeError("JOBAGENT_ENCRYPTION_KEY is not set (generate with `python -m jobagent.security`)")
    return Fernet(key.encode())


def encrypt_json(obj, key: str | None = None) -> bytes:
    return _fernet(key).encrypt(json.dumps(obj).encode())


def decrypt_json(blob: bytes, key: str | None = None):
    try:
        return json.loads(_fernet(key).decrypt(blob))
    except InvalidToken as e:
        raise ValueError("Session data could not be decrypted") from e


def redact(text: str) -> str:
    """Strip secrets before anything is written to ordinary logs."""
    for p in _SECRET_PATTERNS:
        text = p.sub(lambda m: f"{m.group(1)}{m.group(2)}[REDACTED]", text)
    return text


if __name__ == "__main__":
    print(Fernet.generate_key().decode())
