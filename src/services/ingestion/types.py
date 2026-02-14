from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class StackFrame:
    file_path: str
    line_number: int | None
    function_name: str | None
    code_line: str | None


@dataclass
class ParsedError:
    error_type: str
    error_message: str
    file_path: str | None
    line_number: int | None
    stack_frames: list[StackFrame] = field(default_factory=list)
    language_hint: str | None = None
