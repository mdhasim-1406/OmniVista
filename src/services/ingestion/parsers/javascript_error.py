from __future__ import annotations

import re

from src.services.ingestion.parsers.base import BaseParser
from src.services.ingestion.types import ParsedError, StackFrame


class JavaScriptErrorParser(BaseParser):
    ERROR_PATTERN = re.compile(r"^(\w*Error):\s*(.+)$", re.MULTILINE)
    STACK_PATTERN = re.compile(r"at\s+(.*?)\s+\((.*?):(\d+):(\d+)\)")

    def can_parse(self, raw_error: str) -> bool:
        markers = ["TypeError:", "ReferenceError:", "at Object.<anonymous>", "at Module._compile"]
        return any(marker in raw_error for marker in markers)

    def parse(self, raw_error: str) -> ParsedError:
        match = self.ERROR_PATTERN.search(raw_error)
        if match is None:
            error_type = "JavaScriptError"
            error_message = raw_error.splitlines()[0] if raw_error else "Unknown JS error"
        else:
            error_type = match.group(1)
            error_message = match.group(2)

        frames: list[StackFrame] = []
        for function_name, file_path, line_number, _ in self.STACK_PATTERN.findall(raw_error):
            frames.append(
                StackFrame(
                    file_path=file_path,
                    line_number=int(line_number),
                    function_name=function_name,
                    code_line=None,
                )
            )

        top = frames[0] if frames else None
        return ParsedError(
            error_type=error_type,
            error_message=error_message,
            file_path=top.file_path if top else None,
            line_number=top.line_number if top else None,
            stack_frames=frames,
            language_hint="javascript",
        )
