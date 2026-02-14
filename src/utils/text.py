from __future__ import annotations

import re


def truncate(text: str, max_length: int, suffix: str = "...") -> str:
    if len(text) <= max_length:
        return text
    return text[: max(0, max_length - len(suffix))] + suffix


def truncate_middle(text: str, max_length: int) -> str:
    if len(text) <= max_length:
        return text
    marker = "\n[...truncated...]\n"
    keep = max_length - len(marker)
    left = keep // 2
    right = keep - left
    return text[:left] + marker + text[-right:]


def sanitize_for_prompt(text: str) -> str:
    cleaned = text.replace("\x00", "")
    cleaned = re.sub(r"<{2,}|>{2,}|`{3,}", "", cleaned)
    return "\n".join(line.rstrip() for line in cleaned.splitlines()).strip()


def extract_code_block(text: str) -> str | None:
    match = re.search(r"```(?:\w+)?\n([\s\S]*?)```", text)
    if match is None:
        return None
    return match.group(1).strip()
