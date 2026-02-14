from __future__ import annotations

import re
from datetime import UTC, datetime

from src.services.ingestion.types import ParsedError


class Enricher:
    def enrich(self, parsed_error: ParsedError, raw_error: str, metadata: dict) -> dict:
        enriched = dict(metadata)

        language = parsed_error.language_hint or self._detect_language(raw_error)
        framework = self._detect_framework(raw_error)

        if language is not None:
            enriched["language"] = language
        if framework is not None:
            enriched["framework"] = framework

        enriched["normalized_timestamps"] = self._extract_timestamps(raw_error)
        return enriched

    def _detect_language(self, raw_error: str) -> str | None:
        lower = raw_error.lower()
        if "traceback" in lower or "python" in lower:
            return "python"
        if "typeerror" in lower and "at " in raw_error:
            return "javascript"
        if "java.lang" in lower:
            return "java"
        return None

    def _detect_framework(self, raw_error: str) -> str | None:
        lower = raw_error.lower()
        for token, framework in [
            ("django", "Django"),
            ("flask", "Flask"),
            ("fastapi", "FastAPI"),
            ("express", "Express"),
            ("next.js", "Next.js"),
            ("react", "React"),
            ("spring", "Spring"),
            ("rails", "Rails"),
        ]:
            if token in lower:
                return framework
        return None

    def _extract_timestamps(self, raw_error: str) -> list[str]:
        pattern = r"\b\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z)?\b"
        normalized: list[str] = []
        for token in re.findall(pattern, raw_error):
            parsed = token.replace(" ", "T")
            if parsed.endswith("Z"):
                parsed = parsed[:-1]
            try:
                dt = datetime.fromisoformat(parsed).replace(tzinfo=UTC)
            except ValueError:
                continue
            normalized.append(dt.isoformat())
        return normalized
