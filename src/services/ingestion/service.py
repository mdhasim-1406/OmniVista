from __future__ import annotations

from src.core.events import Event, INCIDENT_CREATED
from src.models.enums import LogSource
from src.models.incident import Incident
from src.repositories.unit_of_work import UnitOfWork
from src.services.ingestion.enricher import Enricher
from src.services.ingestion.fingerprinter import Fingerprinter
from src.services.ingestion.parsers.base import BaseParser
from src.services.ingestion.types import ParsedError


class IngestionService:
    def __init__(
        self,
        uow: UnitOfWork,
        event_bus,
        parsers: list[BaseParser],
        fingerprinter: Fingerprinter,
        enricher: Enricher,
    ) -> None:
        self._uow = uow
        self._event_bus = event_bus
        self._parsers = parsers
        self._fingerprinter = fingerprinter
        self._enricher = enricher

    async def ingest(
        self,
        raw_error: str,
        source: LogSource,
        repo_url: str | None,
        branch: str | None,
        metadata: dict,
    ) -> tuple[Incident, bool]:
        parsed = self._parse(raw_error)
        fingerprint = self._fingerprinter.generate(parsed, raw_error)

        async with self._uow:
            existing = await self._uow.incidents.get_by_fingerprint(fingerprint)
            if existing is not None:
                updated = await self._uow.incidents.increment_occurrence(existing.id)
                await self._uow.commit()
                return updated, False

            enriched = self._enricher.enrich(parsed, raw_error, metadata)
            title = f"[{parsed.error_type}] {parsed.error_message[:100]}"
            incident = await self._uow.incidents.create(
                {
                    "fingerprint": fingerprint,
                    "title": title,
                    "raw_error": raw_error,
                    "parsed_error": {
                        "error_type": parsed.error_type,
                        "error_message": parsed.error_message,
                        "file_path": parsed.file_path,
                        "line_number": parsed.line_number,
                        "stack_frames": [frame.__dict__ for frame in parsed.stack_frames],
                        "language_hint": parsed.language_hint,
                    },
                    "source": source,
                    "language": enriched.get("language"),
                    "framework": enriched.get("framework"),
                    "repo_url": repo_url,
                    "branch": branch,
                    "metadata_": enriched,
                }
            )
            await self._uow.commit()

        await self._event_bus.emit(
            Event(
                event_type=INCIDENT_CREATED,
                data={"incident_id": str(incident.id), "severity": None},
            )
        )
        return incident, True

    def _parse(self, raw_error: str) -> ParsedError:
        for parser in self._parsers:
            if parser.can_parse(raw_error):
                return parser.parse(raw_error)
        msg = "No parser available"
        raise ValueError(msg)
