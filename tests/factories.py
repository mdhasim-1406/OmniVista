from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import factory

from src.models.enums import IncidentStatus, LogSource, Severity


class IncidentFactory(factory.DictFactory):
    id = factory.LazyFunction(uuid4)
    fingerprint = factory.LazyFunction(lambda: uuid4().hex[:16])
    title = "[ValueError] bad value"
    raw_error = "ValueError: bad value"
    parsed_error = {"error_type": "ValueError", "error_message": "bad value"}
    source = LogSource.API
    severity = Severity.MEDIUM
    status = IncidentStatus.OPEN
    occurrence_count = 1
    first_seen_at = factory.LazyFunction(lambda: datetime.now(UTC))
    last_seen_at = factory.LazyFunction(lambda: datetime.now(UTC))
    metadata_ = {}
