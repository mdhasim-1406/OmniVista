from src.llm.prompt_builder import PromptBuilder


def test_prompt_contains_schema_instruction():
    system, user = PromptBuilder.build_classification_prompt("ValueError")
    assert "valid JSON" in system
    assert "Respond ONLY with valid JSON" in user


def test_hypothesis_prompt_contains_context_blocks():
    system, user = PromptBuilder.build_hypothesis_prompt(
        raw_error="ValueError: bad",
        classification={"severity": "HIGH"},
        commits=[{"sha": "abc"}],
        similar_fixes=[{"id": "1"}],
    )
    assert "root cause analysis" in system.lower()
    assert "severity" in user
    assert "commits" in user.lower()


def test_verification_prompt_contains_hypothesis_and_diff():
    system, user = PromptBuilder.build_verification_prompt(
        hypothesis={"rank": 1, "title": "bad config"},
        commit_diff="+ DATABASE_URL",
        error="OperationalError",
    )
    assert "verify" in system.lower() or "verification" in system.lower()
    assert "DATABASE_URL" in user


def test_verdict_prompt_contains_verified_hypotheses_and_context():
    system, user = PromptBuilder.build_verdict_prompt(
        error="OperationalError",
        classification={"severity": "HIGH"},
        verified_hypotheses=[{"rank": 1, "status": "confirmed"}],
        context={"summary": "commit risk high"},
    )
    assert "root cause" in system.lower() or "verdict" in system.lower()
    assert "Verified Hypotheses" in user
    assert "context" in user.lower()
