VERIFY_SYSTEM_PROMPT = (
    "You are verifying a hypothesis about what caused a software error. "
    "You will be given the hypothesis, the specific code diff, and the error. "
    "Determine if the hypothesis is confirmed, rejected, or inconclusive."
)

VERIFY_USER_PROMPT_TEMPLATE = """
Hypothesis:
{hypothesis}

Commit Diff:
{diff}

Error:
{raw_error}

Required schema:
{json_schema}
""".strip()
