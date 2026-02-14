from __future__ import annotations

from src.core.exceptions import InsufficientBudgetError
from src.integrations.openrouter.models import MODEL_REGISTRY, ModelSpec, get_model
from src.models.enums import Severity, TaskType


class ModelRouter:
    def __init__(self, monthly_budget_cents: float) -> None:
        self.monthly_budget_cents = monthly_budget_cents
        self._total_spend_cents: float = 0.0
        self._call_counts: dict[str, int] = {}
        self._spend_log: list[dict[str, object]] = []

    def select(self, task: TaskType, severity: Severity | None = None) -> ModelSpec:
        if task == TaskType.CLASSIFICATION:
            candidate = get_model("classifier")
        elif task == TaskType.HYPOTHESIS_GENERATION:
            candidate = get_model("reasoner") if severity == Severity.CRITICAL else get_model("balanced")
        elif task == TaskType.HYPOTHESIS_VERIFICATION:
            candidate = get_model("balanced") if severity == Severity.CRITICAL else get_model("classifier")
        elif task == TaskType.ROOT_CAUSE_SYNTHESIS:
            candidate = get_model("balanced")
        else:
            candidate = get_model("balanced")

        if self._has_budget_for(candidate):
            return candidate

        cheaper = sorted(MODEL_REGISTRY.values(), key=lambda m: m.cost_per_1k_input + m.cost_per_1k_output)
        for model in cheaper:
            if self._has_budget_for(model):
                return model

        raise InsufficientBudgetError(message="Monthly budget exhausted")

    def get_fallback_chain(self, primary: ModelSpec) -> list[ModelSpec]:
        return sorted(
            [model for model in MODEL_REGISTRY.values() if model.id != primary.id],
            key=lambda item: item.reasoning_capability,
            reverse=True,
        )

    def record_spend(self, model: ModelSpec, input_tokens: int, output_tokens: int) -> float:
        input_cost_dollars = (input_tokens / 1000) * model.cost_per_1k_input
        output_cost_dollars = (output_tokens / 1000) * model.cost_per_1k_output
        cost_cents = (input_cost_dollars + output_cost_dollars) * 100

        self._total_spend_cents += cost_cents
        self._call_counts[model.id] = self._call_counts.get(model.id, 0) + 1
        self._spend_log.append(
            {
                "model_id": model.id,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cost_cents": cost_cents,
            }
        )
        return cost_cents

    def get_spend_summary(self) -> dict[str, object]:
        remaining = max(0.0, self.monthly_budget_cents - self._total_spend_cents)
        return {
            "total_spend_cents": self._total_spend_cents,
            "remaining_budget_cents": remaining,
            "per_model_calls": self._call_counts,
            "spend_log": self._spend_log,
        }

    def _has_budget_for(self, model: ModelSpec) -> bool:
        estimated_cents = ((1000 / 1000) * model.cost_per_1k_input + (1000 / 1000) * model.cost_per_1k_output) * 100
        return self._total_spend_cents + estimated_cents <= self.monthly_budget_cents
