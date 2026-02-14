from __future__ import annotations

import json

from pydantic import BaseModel

from src.llm.prompts.classify import CLASSIFY_SYSTEM_PROMPT, CLASSIFY_USER_PROMPT_TEMPLATE
from src.llm.prompts.hypothesize import HYPOTHESIZE_SYSTEM_PROMPT, HYPOTHESIZE_USER_PROMPT_TEMPLATE
from src.llm.prompts.verdict import VERDICT_SYSTEM_PROMPT, VERDICT_USER_PROMPT_TEMPLATE
from src.llm.prompts.verify import VERIFY_SYSTEM_PROMPT, VERIFY_USER_PROMPT_TEMPLATE
from src.schemas.llm import ClassificationResult, HypothesisList, RootCauseVerdict, VerificationResult


class PromptBuilder:
    @staticmethod
    def with_json_schema(prompt: str, schema_json: str) -> str:
        return (
            f"{prompt}\n\n"
            "Respond ONLY with valid JSON matching this exact schema. "
            "No markdown code blocks. No explanations before or after the JSON.\n"
            f"Schema:\n{schema_json}"
        )

    @staticmethod
    def _schema_json(model: type[BaseModel]) -> str:
        return json.dumps(model.model_json_schema(), indent=2)

    @staticmethod
    def build_classification_prompt(raw_error: str) -> tuple[str, str]:
        schema = PromptBuilder._schema_json(ClassificationResult)
        prompt = CLASSIFY_USER_PROMPT_TEMPLATE.format(raw_error=raw_error, json_schema=schema)
        return CLASSIFY_SYSTEM_PROMPT, PromptBuilder.with_json_schema(prompt, schema)

    @staticmethod
    def build_hypothesis_prompt(
        raw_error: str,
        classification: dict[str, object],
        commits: list[dict[str, object]],
        similar_fixes: list[dict[str, object]],
    ) -> tuple[str, str]:
        schema = PromptBuilder._schema_json(HypothesisList)
        prompt = HYPOTHESIZE_USER_PROMPT_TEMPLATE.format(
            raw_error=raw_error,
            classification=json.dumps(classification, indent=2),
            commits=json.dumps(commits, indent=2),
            similar_fixes=json.dumps(similar_fixes, indent=2),
            json_schema=schema,
        )
        return HYPOTHESIZE_SYSTEM_PROMPT, PromptBuilder.with_json_schema(prompt, schema)

    @staticmethod
    def build_verification_prompt(
        hypothesis: dict[str, object],
        commit_diff: str,
        error: str,
    ) -> tuple[str, str]:
        schema = PromptBuilder._schema_json(VerificationResult)
        prompt = VERIFY_USER_PROMPT_TEMPLATE.format(
            hypothesis=json.dumps(hypothesis, indent=2),
            diff=commit_diff,
            raw_error=error,
            json_schema=schema,
        )
        return VERIFY_SYSTEM_PROMPT, PromptBuilder.with_json_schema(prompt, schema)

    @staticmethod
    def build_verdict_prompt(
        error: str,
        classification: dict[str, object],
        verified_hypotheses: list[dict[str, object]],
        context: dict[str, object],
    ) -> tuple[str, str]:
        schema = PromptBuilder._schema_json(RootCauseVerdict)
        prompt = VERDICT_USER_PROMPT_TEMPLATE.format(
            raw_error=error,
            classification=json.dumps(classification, indent=2),
            verified_hypotheses=json.dumps(verified_hypotheses, indent=2),
            context_summary=json.dumps(context, indent=2),
            json_schema=schema,
        )
        return VERDICT_SYSTEM_PROMPT, PromptBuilder.with_json_schema(prompt, schema)
