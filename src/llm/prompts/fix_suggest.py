FIX_SYSTEM_PROMPT = "You suggest concrete and safe software fixes. Respond strictly in JSON."

FIX_USER_PROMPT_TEMPLATE = """
Error:
{raw_error}

Root cause summary:
{root_cause}

Provide a practical fix strategy.
Required schema:
{json_schema}
""".strip()
