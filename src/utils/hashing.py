from __future__ import annotations

import hashlib
import re


def _normalize(text: str) -> str:
    normalized = re.sub(r"\b\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z)?\b", "", text)
    normalized = re.sub(r"0x[0-9a-fA-F]+", "", normalized)
    normalized = re.sub(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F-]{27}\b", "", normalized)
    normalized = re.sub(r"\d+", "", normalized)
    return " ".join(normalized.lower().split())


def fingerprint_error(text: str) -> str:
    return hashlib.sha256(_normalize(text).encode("utf-8")).hexdigest()


def hash_prompt(prompt: str, model: str, temperature: float) -> str:
    payload = f"{model}|{temperature}|{prompt}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()
