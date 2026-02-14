from src.services.ingestion.parsers.generic_log import GenericLogParser
from src.services.ingestion.parsers.javascript_error import JavaScriptErrorParser
from src.services.ingestion.parsers.python_traceback import PythonTracebackParser


def test_python_parser_detects_traceback():
    parser = PythonTracebackParser()
    raw = "Traceback (most recent call last):\nValueError: bad"
    assert parser.can_parse(raw)
    parsed = parser.parse(raw)
    assert parsed.error_type == "ValueError"


def test_javascript_parser_detects_type_error():
    parser = JavaScriptErrorParser()
    raw = "TypeError: x is undefined\n at fn (a.js:1:2)"
    assert parser.can_parse(raw)
    parsed = parser.parse(raw)
    assert parsed.language_hint == "javascript"


def test_generic_parser_fallback():
    parser = GenericLogParser()
    raw = "no clear pattern"
    parsed = parser.parse(raw)
    assert parsed.error_type == "UnknownError"


def test_python_parser_rejects_non_traceback():
    parser = PythonTracebackParser()
    assert parser.can_parse("ValueError: bad input") is False


def test_python_parser_extracts_top_frame():
    parser = PythonTracebackParser()
    raw = (
        "Traceback (most recent call last):\n"
        "  File \"/srv/app/a.py\", line 10, in outer\n"
        "    call()\n"
        "  File \"/srv/app/b.py\", line 21, in inner\n"
        "    raise RuntimeError('boom')\n"
        "RuntimeError: boom"
    )
    parsed = parser.parse(raw)
    assert parsed.file_path == "/srv/app/b.py"
    assert parsed.line_number == 21
    assert len(parsed.stack_frames) == 2


def test_python_parser_handles_missing_error_message():
    parser = PythonTracebackParser()
    raw = "Traceback (most recent call last):\nMemoryError"
    parsed = parser.parse(raw)
    assert parsed.error_type == "MemoryError"
    assert parsed.error_message == ""


def test_javascript_parser_rejects_unknown_text():
    parser = JavaScriptErrorParser()
    assert parser.can_parse("some generic log") is False


def test_javascript_parser_default_error_type_when_pattern_missing():
    parser = JavaScriptErrorParser()
    raw = "at Object.<anonymous> (/srv/app/index.js:10:2)"
    parsed = parser.parse(raw)
    assert parsed.error_type == "JavaScriptError"
    assert parsed.line_number == 10


def test_javascript_parser_extracts_first_frame_location():
    parser = JavaScriptErrorParser()
    raw = (
        "ReferenceError: foo is not defined\n"
        "    at doWork (/srv/app/work.js:15:3)\n"
        "    at main (/srv/app/main.js:31:1)"
    )
    parsed = parser.parse(raw)
    assert parsed.file_path == "/srv/app/work.js"
    assert parsed.line_number == 15
    assert len(parsed.stack_frames) == 2


def test_generic_parser_detects_error_keyword_case_insensitive():
    parser = GenericLogParser()
    raw = "fatal: disk unavailable"
    parsed = parser.parse(raw)
    assert parsed.error_type.upper() == "FATAL"


def test_generic_parser_uses_first_non_empty_line_as_message():
    parser = GenericLogParser()
    raw = "\n\nERROR happened\nsecondary details"
    parsed = parser.parse(raw)
    assert parsed.error_message == "ERROR happened"
