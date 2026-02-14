from __future__ import annotations

import tiktoken

from src.integrations.openrouter.models import ModelSpec
from src.utils.text import truncate_middle


def estimate_tokens(text: str, model: str = "gpt-4") -> int:
    try:
        encoder = tiktoken.encoding_for_model(model)
    except KeyError:
        encoder = tiktoken.get_encoding("cl100k_base")
    return len(encoder.encode(text))


def will_fit_context(text: str, model: ModelSpec, reserved_for_output: int = 2000) -> bool:
    return estimate_tokens(text, model.id) + reserved_for_output <= model.context_window


def truncate_to_fit(text: str, max_tokens: int) -> str:
    if estimate_tokens(text) <= max_tokens:
        return text

    left = 1
    right = len(text)
    best = text

    while left <= right:
        mid = (left + right) // 2
        candidate = truncate_middle(text, mid)
        tokens = estimate_tokens(candidate)
        if tokens <= max_tokens:
            best = candidate
            left = mid + 1
        else:
            right = mid - 1
    return best
