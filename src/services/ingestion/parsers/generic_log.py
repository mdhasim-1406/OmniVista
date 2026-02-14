from __future__ import annotations

import re

from src.services.ingestion.parsers.base import BaseParser
from src.services.ingestion.types import ParsedError


class GenericLogParser(BaseParser):
    def can_parse(self, raw_error: str) -> bool:
        return True

    def parse(self, raw_error: str) -> ParsedError:
        lines = [line.strip() for line in raw_error.splitlines() if line.strip()]
        first_line = lines[0] if lines else raw_error[:200]
        keyword_match = re.search(r"(ERROR|FATAL|Exception|Error|FAILED)", raw_error, re.IGNORECASE)

        if keyword_match is None:
            return ParsedError(
                error_type="UnknownError",
                error_message=first_line[:200],
                file_path=None,
                line_number=None,
            )

        return ParsedError(
            error_type=str(keyword_match.group(1)),
            error_message=first_line[:200],
            file_path=None,
            line_number=None,
        )
