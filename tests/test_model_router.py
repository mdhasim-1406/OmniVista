import pytest

from src.core.exceptions import InsufficientBudgetError
from src.integrations.openrouter.router import ModelRouter
from src.models.enums import Severity, TaskType


def test_routes_by_task_and_severity():
    router = ModelRouter(monthly_budget_cents=1000)
    assert "llama" in router.select(TaskType.CLASSIFICATION).id
    assert "deepseek" in router.select(TaskType.HYPOTHESIS_GENERATION, severity=Severity.CRITICAL).id


def test_verification_routes_balanced_for_critical():
    router = ModelRouter(monthly_budget_cents=1000)
    model = router.select(TaskType.HYPOTHESIS_VERIFICATION, severity=Severity.CRITICAL)
    assert "llama" in model.id


def test_root_cause_routes_to_reasoner():
    router = ModelRouter(monthly_budget_cents=1000)
    model = router.select(TaskType.ROOT_CAUSE_SYNTHESIS)
    assert "llama" in model.id


def test_record_spend_updates_summary():
    router = ModelRouter(monthly_budget_cents=1000)
    model = router.select(TaskType.CLASSIFICATION)
    cost = router.record_spend(model, input_tokens=500, output_tokens=500)
    summary = router.get_spend_summary()
    assert cost >= 0
    assert summary["per_model_calls"][model.id] == 1


def test_raises_when_budget_exhausted():
    router = ModelRouter(monthly_budget_cents=-1)
    with pytest.raises(InsufficientBudgetError):
        router.select(TaskType.CLASSIFICATION)
