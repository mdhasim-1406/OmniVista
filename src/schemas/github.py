from __future__ import annotations

from pydantic import BaseModel


class FileChange(BaseModel):
    filename: str
    status: str
    additions: int
    deletions: int
    patch: str | None


class CommitInfo(BaseModel):
    sha: str
    message: str
    author: str
    timestamp: str
    url: str


class DiffSummary(BaseModel):
    commit_sha: str
    files_changed: list[FileChange]
    has_dependency_change: bool
    has_config_change: bool
    total_additions: int
    total_deletions: int


class WebhookPayload(BaseModel):
    ref: str
    commits: list[dict[str, object]]
    repository: dict[str, object]
