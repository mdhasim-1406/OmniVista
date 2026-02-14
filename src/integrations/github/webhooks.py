from __future__ import annotations

import hashlib
import hmac

from src.schemas.github import WebhookPayload


def verify_signature(payload_body: bytes, signature_header: str, secret: str) -> bool:
    if not signature_header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(secret.encode("utf-8"), payload_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header)


def parse_push_event(payload: dict) -> WebhookPayload:
    return WebhookPayload(
        ref=str(payload.get("ref", "")),
        commits=list(payload.get("commits", [])),
        repository=dict(payload.get("repository", {})),
    )
