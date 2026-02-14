from __future__ import annotations

import hashlib
import re

from src.services.ingestion.types import ParsedError


class Fingerprinter:
    def generate(self, parsed_error: ParsedError, raw_error: str) -> str:
        if parsed_error.error_type and parsed_error.error_message:
            base = f"{parsed_error.error_type}:{self._normalize(parsed_error.error_message)}"
        else:
            base = self._normalize(raw_error)

        if parsed_error.stack_frames:
            top_functions = ":".join(
                frame.function_name or "unknown" for frame in parsed_error.stack_frames[:3]
            )
            base = f"{base}:{top_functions}"

        return hashlib.sha256(base.encode("utf-8")).hexdigest()[:16]

    def _normalize(self, message: str) -> str:
        value = message
        value = re.sub(r"/[\w./-]+", "<path>", value)
        value = re.sub(r"\bline\s+\d+\b", "line <n>", value, flags=re.IGNORECASE)
        value = re.sub(r"0x[0-9a-fA-F]+", "<addr>", value)
        value = re.sub(r"\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2}(?:\.\d+)?", "<ts>", value)
        value = re.sub(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F-]{27}\b", "<uuid>", value)
        return " ".join(value.lower().split())
