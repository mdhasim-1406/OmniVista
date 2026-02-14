from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class SynapseError(Exception):
    message: str
    error_code: str = "SYNAPSE_ERROR"
    details: dict[str, Any] = field(default_factory=dict)
    status_code: int = 500

    def __str__(self) -> str:
        return self.message


class ConfigurationError(SynapseError):
    error_code = "CONFIGURATION_ERROR"


class DatabaseError(SynapseError):
    error_code = "DATABASE_ERROR"


class ExternalServiceError(SynapseError):
    error_code = "EXTERNAL_SERVICE_ERROR"


class OpenRouterError(ExternalServiceError):
    error_code = "OPENROUTER_ERROR"


class ModelNotAvailableError(OpenRouterError):
    error_code = "OPENROUTER_MODEL_UNAVAILABLE"


class RateLimitError(OpenRouterError):
    error_code = "OPENROUTER_RATE_LIMIT"


class InsufficientBudgetError(OpenRouterError):
    error_code = "OPENROUTER_INSUFFICIENT_BUDGET"


class InvalidResponseError(OpenRouterError):
    error_code = "OPENROUTER_INVALID_RESPONSE"


class GitHubError(ExternalServiceError):
    error_code = "GITHUB_ERROR"


class RepoNotFoundError(GitHubError):
    error_code = "GITHUB_REPO_NOT_FOUND"


class AuthenticationError(GitHubError):
    error_code = "GITHUB_AUTHENTICATION_ERROR"


class GitHubRateLimitError(GitHubError):
    error_code = "GITHUB_RATE_LIMIT"


class CircuitOpenError(ExternalServiceError):
    error_code = "CIRCUIT_OPEN"


class PipelineError(SynapseError):
    error_code = "PIPELINE_ERROR"


class PipelineStageError(PipelineError):
    error_code = "PIPELINE_STAGE_ERROR"

    def __init__(self, message: str, stage_name: str, details: dict[str, Any] | None = None) -> None:
        merged_details = details or {}
        merged_details["stage_name"] = stage_name
        super().__init__(message=message, details=merged_details)


class PipelineAbortError(PipelineError):
    error_code = "PIPELINE_ABORT"


class StructuredOutputError(SynapseError):
    error_code = "STRUCTURED_OUTPUT_ERROR"


class JsonParsingError(StructuredOutputError):
    error_code = "JSON_PARSING_ERROR"


class SchemaValidationError(StructuredOutputError):
    error_code = "SCHEMA_VALIDATION_ERROR"


class MaxRetriesExceededError(StructuredOutputError):
    error_code = "MAX_RETRIES_EXCEEDED"


class IngestionError(SynapseError):
    error_code = "INGESTION_ERROR"


class UnsupportedLogFormatError(IngestionError):
    error_code = "UNSUPPORTED_LOG_FORMAT"


class DuplicateIncidentError(IngestionError):
    error_code = "DUPLICATE_INCIDENT"


class NotFoundError(SynapseError):
    error_code = "NOT_FOUND"
    status_code = 404


class IncidentNotFoundError(NotFoundError):
    error_code = "INCIDENT_NOT_FOUND"


class InvestigationNotFoundError(NotFoundError):
    error_code = "INVESTIGATION_NOT_FOUND"
