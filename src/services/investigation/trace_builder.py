from __future__ import annotations

from src.models.enums import StepType


class TraceBuilder:
    def __init__(self) -> None:
        self._steps: list[dict[str, object]] = []
        self._sequence = 0

    def reset(self) -> None:
        self._steps = []
        self._sequence = 0

    def add_step(
        self,
        stage: StepType,
        action: str,
        result: dict[str, object] | None = None,
        model_used: str | None = None,
        tokens: int = 0,
        cost: float = 0.0,
        reasoning: str | None = None,
        duration_ms: int | None = None,
        was_cached: bool = False,
        self_correction_attempts: int = 0,
    ) -> None:
        self._sequence += 1
        self._steps.append(
            {
                "sequence": self._sequence,
                "stage": stage,
                "action": action,
                "result_data": result,
                "result_summary": None if result is None else str(result)[:300],
                "model_used": model_used,
                "tokens_used": tokens,
                "cost_cents": cost,
                "reasoning": reasoning,
                "duration_ms": duration_ms,
                "was_cached": was_cached,
                "self_correction_attempts": self_correction_attempts,
            }
        )

    def get_steps(self) -> list[dict[str, object]]:
        return list(self._steps)

    def get_summary(self) -> str:
        return "\n".join(
            f"{step['sequence']}. {step['stage'].value}: {step['action']}" for step in self._steps
        )
