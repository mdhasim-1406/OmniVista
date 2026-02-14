from __future__ import annotations

from uuid import UUID

from src.core.events import Event, INCIDENT_UPDATED
from src.llm.orchestrator import LLMOrchestrator
from src.repositories.unit_of_work import UnitOfWork
from src.schemas.llm import ClassificationResult
from src.services.ingestion.types import ParsedError
from src.services.triage.rules_engine import RulesEngine


class TriageService:
    def __init__(
        self,
        uow: UnitOfWork,
        llm_orchestrator: LLMOrchestrator,
        rules_engine: RulesEngine,
        event_bus,
    ) -> None:
        self._uow = uow
        self._llm_orchestrator = llm_orchestrator
        self._rules_engine = rules_engine
        self._event_bus = event_bus

    async def triage(self, incident_id: UUID, correlation_id: str) -> ClassificationResult:
        async with self._uow:
            incident = await self._uow.incidents.get_by_id(incident_id)
            if incident is None:
                msg = f"Incident {incident_id} not found"
                raise ValueError(msg)

            parsed = ParsedError(
                error_type=(incident.parsed_error or {}).get("error_type", "UnknownError"),
                error_message=(incident.parsed_error or {}).get("error_message", ""),
                file_path=(incident.parsed_error or {}).get("file_path"),
                line_number=(incident.parsed_error or {}).get("line_number"),
            )
            rule_severity = self._rules_engine.evaluate(parsed, incident.raw_error)

            if rule_severity is not None:
                classification = ClassificationResult(
                    severity=rule_severity,
                    category="unknown",
                    language=incident.language or "unknown",
                    framework=incident.framework,
                    error_type=parsed.error_type,
                    one_line_summary=incident.title[:100],
                )
            else:
                classification, _ = await self._llm_orchestrator.classify(incident.raw_error, correlation_id)

            incident.severity = classification.severity
            incident.language = classification.language
            incident.framework = classification.framework
            await self._uow.commit()

        await self._event_bus.emit(
            Event(
                event_type=INCIDENT_UPDATED,
                data={"incident_id": str(incident_id), "severity": classification.severity.value},
                correlation_id=correlation_id,
            )
        )

        return classification
