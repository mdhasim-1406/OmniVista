CLASSIFY_SYSTEM_PROMPT = (
    "You are an error classification expert. You analyze software errors and classify them precisely. "
    "Always respond with valid JSON matching the provided schema."
)

CLASSIFY_USER_PROMPT_TEMPLATE = """
Analyze the following software error and classify it.

Raw Error:
{raw_error}

Rules for severity:
- CRITICAL: Data loss, security breach, entire service down, unhandled crash in production
- HIGH: Major feature broken, significant performance degradation, affecting multiple users
- MEDIUM: Feature partially broken, workaround exists, non-critical service degraded
- LOW: Cosmetic issue, deprecation warning, minor logging error, test failure

Required schema:
{json_schema}
""".strip()
