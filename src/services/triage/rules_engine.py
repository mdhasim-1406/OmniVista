from __future__ import annotations

from src.models.enums import Severity
from src.services.ingestion.types import ParsedError


class RulesEngine:
    def evaluate(self, parsed_error: ParsedError, raw_error: str) -> Severity | None:
        err = parsed_error.error_type.lower()
        message = raw_error.lower()

        if err in {"outofmemoryerror", "memoryerror", "segmentationfault", "sigsegv"}:
            return Severity.CRITICAL
        if err in {"databaseerror", "operationalerror"} and "connect" in message:
            return Severity.HIGH
        if err in {"importerror", "modulenotfounderror"}:
            return Severity.MEDIUM
        if err in {"deprecationwarning", "pendingdeprecationwarning"}:
            return Severity.LOW
        if err == "syntaxerror":
            return Severity.HIGH
        if err == "permissionerror" or " 403" in message:
            return Severity.HIGH
        if err == "filenotfounderror":
            return Severity.MEDIUM
        if err in {"timeouterror", "connectiontimeout"}:
            return Severity.HIGH
        return None
