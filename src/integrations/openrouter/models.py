from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelSpec:
    id: str
    name: str
    cost_per_1k_input: float
    cost_per_1k_output: float
    context_window: int
    supports_json_mode: bool
    avg_latency_ms: int
    reasoning_capability: int
    speed_tier: str


MODEL_REGISTRY: dict[str, ModelSpec] = {
    "classifier": ModelSpec(
        id="meta-llama/llama-3.3-70b-instruct:free",
        name="Llama 3.3 70B Instruct",
        cost_per_1k_input=0.00005,
        cost_per_1k_output=0.00008,
        context_window=128000,
        supports_json_mode=False,
        avg_latency_ms=900,
        reasoning_capability=4,
        speed_tier="fast",
    ),
    "reasoner": ModelSpec(
        id="deepseek/deepseek-r1-0528:free",
        name="DeepSeek R1",
        cost_per_1k_input=0.0,
        cost_per_1k_output=0.0,
        context_window=128000,
        supports_json_mode=False,
        avg_latency_ms=4500,
        reasoning_capability=10,
        speed_tier="slow",
    ),
    "balanced": ModelSpec(
        id="meta-llama/llama-3.3-70b-instruct:free",
        name="Llama 3.3 70B Instruct (Balanced)",
        cost_per_1k_input=0.00005,
        cost_per_1k_output=0.00008,
        context_window=128000,
        supports_json_mode=False,
        avg_latency_ms=900,
        reasoning_capability=7,
        speed_tier="fast",
    ),
    "fallback": ModelSpec(
        id="meta-llama/llama-3.3-70b-instruct:free",
        name="Llama 3.3 70B Instruct (Fallback)",
        cost_per_1k_input=0.00005,
        cost_per_1k_output=0.00008,
        context_window=128000,
        supports_json_mode=False,
        avg_latency_ms=900,
        reasoning_capability=6,
        speed_tier="fast",
    ),
}


def get_model(role: str) -> ModelSpec:
    return MODEL_REGISTRY[role]


def get_all_models() -> dict[str, ModelSpec]:
    return MODEL_REGISTRY
