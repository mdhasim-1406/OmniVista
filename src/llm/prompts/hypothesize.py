HYPOTHESIZE_SYSTEM_PROMPT = (
    "You are a senior software engineer performing root cause analysis. "
    "You examine errors alongside recent code changes to identify what likely caused the issue. "
    "Think step by step. Consider multiple possibilities and rank them by likelihood."
)

HYPOTHESIZE_USER_PROMPT_TEMPLATE = """
## Error
{raw_error}

## Classification
{classification}

## Recent Commits
{commits}

## Similar Past Incidents
{similar_fixes}

## Task
Generate exactly 3 hypotheses ranked by likelihood.
For each, provide evidence from commits, affected files, confidence score, and reasoning.

Required schema:
{json_schema}
""".strip()
