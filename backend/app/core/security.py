"""Password, opaque-token and TOTP-secret cryptographic helpers."""

import base64
import hashlib
import secrets
from functools import lru_cache

from cryptography.fernet import Fernet
from pwdlib import PasswordHash

from app.core.config import get_settings

PASSWORD_HASHER = PasswordHash.recommended()


def new_token(byte_count: int = 32) -> str:
    return secrets.token_urlsafe(byte_count)


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def hash_password(password: str) -> str:
    return PASSWORD_HASHER.hash(password)


def verify_password(password: str, encoded: str | None) -> bool:
    if not encoded:
        # Keep the invalid-user path similar in cost to an Argon2 verification.
        PASSWORD_HASHER.hash(password)
        return False
    try:
        return PASSWORD_HASHER.verify(password, encoded)
    except (ValueError, TypeError):
        return False


def password_policy_errors(password: str) -> list[str]:
    failures: list[str] = []
    if len(password) < 12:
        failures.append("Use at least 12 characters.")
    if not any(char.islower() for char in password):
        failures.append("Add a lowercase letter.")
    if not any(char.isupper() for char in password):
        failures.append("Add an uppercase letter.")
    if not any(char.isdigit() for char in password):
        failures.append("Add a number.")
    if not any(not char.isalnum() for char in password):
        failures.append("Add a symbol.")
    return failures


@lru_cache(maxsize=1)
def _fernet() -> Fernet:
    configured = get_settings().mfa_encryption_key
    if configured:
        material = configured.get_secret_value().encode("utf-8")
    else:
        if get_settings().environment != "test":
            raise RuntimeError("CHIETA_MFA_ENCRYPTION_KEY is required for authenticator setup")
        material = b"chieta-unit-tests-only-mfa-key"
    key = base64.urlsafe_b64encode(hashlib.sha256(material).digest())
    return Fernet(key)


def encrypt_mfa_secret(secret: str) -> str:
    return _fernet().encrypt(secret.encode("utf-8")).decode("ascii")


def decrypt_mfa_secret(encrypted: str) -> str:
    return _fernet().decrypt(encrypted.encode("ascii")).decode("utf-8")
