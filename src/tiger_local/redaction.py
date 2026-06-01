from __future__ import annotations

from typing import Any


SENSITIVE_KEYS = {
    "account",
    "account_id",
    "secret_key",
    "private_key",
    "private_key_pk1",
    "token",
    "license",
}


def mask_value(value: Any, *, visible: int = 4) -> Any:
    if value is None:
        return None
    text = str(value)
    if len(text) <= visible:
        return "*" * len(text)
    return f"{'*' * max(4, len(text) - visible)}{text[-visible:]}"


def redact(obj: Any) -> Any:
    if isinstance(obj, dict):
        redacted: dict[str, Any] = {}
        for key, value in obj.items():
            key_text = str(key)
            if key_text.lower() in SENSITIVE_KEYS:
                redacted[key_text] = mask_value(value)
            else:
                redacted[key_text] = redact(value)
        return redacted
    if isinstance(obj, list):
        return [redact(item) for item in obj]
    return obj


def account_for_audit(account: str | None) -> str | None:
    masked = mask_value(account)
    return str(masked) if masked is not None else None

