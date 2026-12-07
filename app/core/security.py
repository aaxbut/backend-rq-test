import hashlib
import json
import secrets
from typing import Any

API_KEY_PREFIX = 'pk_'
API_KEY_BYTES = 32
PREFIX_SHOWN_CHARS = 12


def generate_api_key() -> tuple[str, str, str]:
    """Return ``(plain_key, sha256_hash, display_prefix)``."""
    plain = API_KEY_PREFIX + secrets.token_urlsafe(API_KEY_BYTES)
    return plain, hash_api_key(plain), plain[:PREFIX_SHOWN_CHARS]


def hash_api_key(api_key: str) -> str:
    """Hash a random high-entropy key; a slow KDF is unnecessary for those."""
    return hashlib.sha256(api_key.encode()).hexdigest()


def request_fingerprint(payload: dict[str, Any]) -> str:
    """Stable sha256 of a JSON-serialisable request body."""
    canonical = json.dumps(payload, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(canonical.encode()).hexdigest()
