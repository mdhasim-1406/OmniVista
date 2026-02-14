import pytest

from src.core.exceptions import MaxRetriesExceededError
from src.llm.structured_output import StructuredOutputParser
from src.schemas.llm import ClassificationResult


class FakeClient:
    def __init__(self, responses, model_used: str = "fake"):
        self._responses = responses
        self._idx = 0
        self._model_used = model_used

    async def complete(self, **kwargs):
        content = self._responses[self._idx]
        self._idx += 1
        return type("Resp", (), {"content": content, "total_tokens": 10, "model_used": self._model_used})


class ByModelClient:
    def __init__(self):
        self.calls: list[str] = []

    async def complete(self, **kwargs):
        model = kwargs["model"]
        self.calls.append(model)
        if model == "primary-model":
            return type("Resp", (), {"content": "{invalid", "total_tokens": 7, "model_used": model})
        return type(
            "Resp",
            (),
            {
                "content": '{"severity":"HIGH","category":"runtime_error","language":"python","framework":null,"error_type":"ValueError","one_line_summary":"runtime error"}',
                "total_tokens": 9,
                "model_used": model,
            },
        )


@pytest.mark.asyncio
async def test_self_correction_loop_succeeds():
    client = FakeClient([
        "{\"severity\":\"HIGH\"",
        "{\"severity\":\"HIGH\",\"category\":\"runtime_error\",\"language\":\"python\",\"framework\":null,\"error_type\":\"ValueError\",\"one_line_summary\":\"runtime error\"}",
    ])
    parser = StructuredOutputParser(client, max_retries=2)
    parsed, meta = await parser.parse("x", "y", ClassificationResult, "fake", "cid")
    assert parsed.severity.value == "HIGH"
    assert meta.attempts == 2


@pytest.mark.asyncio
async def test_direct_strategy_succeeds_immediately():
    client = FakeClient([
        '{"severity":"MEDIUM","category":"validation","language":"python","framework":null,"error_type":"TypeError","one_line_summary":"bad type"}'
    ])
    parser = StructuredOutputParser(client, max_retries=2)
    parsed, meta = await parser.parse("x", "y", ClassificationResult, "fake", "cid")
    assert parsed.category == "validation"
    assert meta.final_strategy == "direct"


@pytest.mark.asyncio
async def test_code_block_strategy_extracts_json():
    client = FakeClient([
        "```json\n{\"severity\":\"LOW\",\"category\":\"warning\",\"language\":\"python\",\"framework\":null,\"error_type\":\"DeprecationWarning\",\"one_line_summary\":\"deprecated\"}\n```"
    ])
    parser = StructuredOutputParser(client)
    parsed, meta = await parser.parse("x", "y", ClassificationResult, "fake", "cid")
    assert parsed.severity.value == "LOW"
    assert meta.final_strategy == "code_block"


@pytest.mark.asyncio
async def test_brace_extraction_strategy_works_with_noise():
    client = FakeClient([
        "noise before {\"severity\":\"HIGH\",\"category\":\"runtime\",\"language\":\"python\",\"framework\":null,\"error_type\":\"RuntimeError\",\"one_line_summary\":\"runtime\"} noise after"
    ])
    parser = StructuredOutputParser(client)
    parsed, meta = await parser.parse("x", "y", ClassificationResult, "fake", "cid")
    assert parsed.error_type == "RuntimeError"
    assert meta.final_strategy == "brace_extraction"


@pytest.mark.asyncio
async def test_partial_repair_strategy_handles_missing_brace():
    client = FakeClient([
        '{"severity":"HIGH","category":"runtime","language":"python","framework":null,"error_type":"RuntimeError","one_line_summary":"runtime"'
    ])
    parser = StructuredOutputParser(client)
    parsed, meta = await parser.parse("x", "y", ClassificationResult, "fake", "cid")
    assert parsed.severity.value == "HIGH"
    assert meta.final_strategy == "partial_repair"


@pytest.mark.asyncio
async def test_fallback_model_is_used_after_primary_failures():
    client = ByModelClient()
    parser = StructuredOutputParser(client, max_retries=1, fallback_model="backup-model")
    parsed, meta = await parser.parse("x", "y", ClassificationResult, "primary-model", "cid")
    assert parsed.language == "python"
    assert meta.fell_back is True
    assert meta.model_used == "backup-model"
    assert client.calls == ["primary-model", "backup-model"]


@pytest.mark.asyncio
async def test_raises_after_exhaustion_without_fallback():
    client = FakeClient(["{bad", "{still bad"])
    parser = StructuredOutputParser(client, max_retries=2)
    with pytest.raises(MaxRetriesExceededError):
        await parser.parse("x", "y", ClassificationResult, "fake", "cid")
