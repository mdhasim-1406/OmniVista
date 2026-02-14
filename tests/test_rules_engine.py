from src.models.enums import Severity
from src.services.ingestion.types import ParsedError
from src.services.triage.rules_engine import RulesEngine


def test_memory_error_is_critical():
    rule = RulesEngine()
    out = rule.evaluate(ParsedError("MemoryError", "oom", None, None), "MemoryError: oom")
    assert out == Severity.CRITICAL


def test_operational_error_with_connect_is_high():
    rule = RulesEngine()
    out = rule.evaluate(
        ParsedError("OperationalError", "connect failed", None, None),
        "OperationalError: failed to connect to database",
    )
    assert out == Severity.HIGH


def test_import_error_is_medium():
    rule = RulesEngine()
    out = rule.evaluate(ParsedError("ImportError", "missing package", None, None), "ImportError: missing")
    assert out == Severity.MEDIUM


def test_deprecation_warning_is_low():
    rule = RulesEngine()
    out = rule.evaluate(
        ParsedError("DeprecationWarning", "legacy path", None, None),
        "DeprecationWarning: legacy path",
    )
    assert out == Severity.LOW


def test_permission_error_is_high():
    rule = RulesEngine()
    out = rule.evaluate(ParsedError("PermissionError", "forbidden", None, None), "PermissionError: forbidden")
    assert out == Severity.HIGH


def test_timeout_error_is_high():
    rule = RulesEngine()
    out = rule.evaluate(ParsedError("TimeoutError", "timed out", None, None), "TimeoutError: timed out")
    assert out == Severity.HIGH


def test_unknown_error_returns_none():
    rule = RulesEngine()
    out = rule.evaluate(ParsedError("SomethingElse", "x", None, None), "SomethingElse: x")
    assert out is None
