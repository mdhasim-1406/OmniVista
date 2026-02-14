from __future__ import annotations

import re

from src.services.ingestion.parsers.base import BaseParser
from src.services.ingestion.types import ParsedError, StackFrame


class PythonTracebackParser(BaseParser):
    def can_parse(self, raw_error: str) -> bool:
        return "Traceback (most recent call last)" in raw_error

    def parse(self, raw_error: str) -> ParsedError:
        frame_pattern = re.compile(r'File "([^"]+)", line (\d+), in ([^\n]+)\n\s*(.*)')
        frames: list[StackFrame] = []
        for file_path, line_num, function_name, code_line in frame_pattern.findall(raw_error):
            frames.append(
                StackFrame(
                    file_path=file_path,
                    line_number=int(line_num),
                    function_name=function_name.strip(),
                    code_line=code_line.strip() or None,
                )
            )

        last_line = raw_error.strip().splitlines()[-1] if raw_error.strip() else "UnknownError"
        if ":" in last_line:
            error_type, error_message = last_line.split(":", 1)
        else:
            error_type, error_message = last_line, ""

        top = frames[-1] if frames else None
        return ParsedError(
            error_type=error_type.strip(),
            error_message=error_message.strip(),
            file_path=top.file_path if top else None,
            line_number=top.line_number if top else None,
            stack_frames=frames,
            language_hint="python",
        )
