VERDICT_SYSTEM_PROMPT = (
    "You are delivering a final root cause analysis verdict. "
    "Synthesize all evidence and verification results into a clear, actionable conclusion."
)

VERDICT_USER_PROMPT_TEMPLATE = """
Raw Error:
{raw_error}

Classification:
{classification}

Verified Hypotheses:
{verified_hypotheses}

Context Summary:
{context_summary}

Required schema:
{json_schema}
""".strip()
