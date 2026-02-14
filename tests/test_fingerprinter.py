from src.services.ingestion.fingerprinter import Fingerprinter
from src.services.ingestion.types import ParsedError, StackFrame


def test_fingerprints_stable_for_same_error():
    fp = Fingerprinter()
    parsed = ParsedError("ValueError", "bad input line 42", None, None)
    one = fp.generate(parsed, "ValueError: bad input line 42")
    two = fp.generate(parsed, "ValueError: bad input line 99")
    assert one == two


def test_fingerprints_different_for_different_errors():
    fp = Fingerprinter()
    a = fp.generate(ParsedError("ValueError", "a", None, None), "a")
    b = fp.generate(ParsedError("TypeError", "b", None, None), "b")
    assert a != b


def test_path_normalization_keeps_fingerprint_stable():
    fp = Fingerprinter()
    p1 = ParsedError("IOError", "cannot open /srv/app/a.txt", None, None)
    p2 = ParsedError("IOError", "cannot open /tmp/b.txt", None, None)
    assert fp.generate(p1, "x") == fp.generate(p2, "x")


def test_memory_address_normalization_keeps_fingerprint_stable():
    fp = Fingerprinter()
    p1 = ParsedError("RuntimeError", "pointer 0xabc123", None, None)
    p2 = ParsedError("RuntimeError", "pointer 0xdef987", None, None)
    assert fp.generate(p1, "x") == fp.generate(p2, "x")


def test_stack_frames_influence_fingerprint():
    fp = Fingerprinter()
    base = ParsedError("ValueError", "bad input", None, None)
    with_frames = ParsedError(
        "ValueError",
        "bad input",
        None,
        None,
        stack_frames=[StackFrame(file_path="a.py", line_number=1, function_name="f", code_line=None)],
    )
    assert fp.generate(base, "x") != fp.generate(with_frames, "x")
