from __future__ import annotations

import asyncio
import base64
from datetime import UTC, datetime

import httpx

from src.core.exceptions import AuthenticationError, GitHubError, GitHubRateLimitError, RepoNotFoundError
from src.schemas.github import CommitInfo, DiffSummary, FileChange
from src.utils.circuit_breaker import CircuitBreaker

DEPENDENCY_FILES = {
    "requirements.txt",
    "pyproject.toml",
    "package.json",
    "package-lock.json",
    "go.mod",
    "cargo.toml",
    "pom.xml",
    "gemfile",
}

CONFIG_FILES = {
    ".env",
    "config.yaml",
    "config.yml",
    "docker-compose.yml",
    "nginx.conf",
}


class GitHubClient:
    def __init__(self, token: str | None, timeout: int = 30) -> None:
        headers = {"Accept": "application/vnd.github.v3+json"}
        if token:
            headers["Authorization"] = f"token {token}"

        self._client = httpx.AsyncClient(
            base_url="https://api.github.com",
            headers=headers,
            timeout=timeout,
        )
        self._breaker = CircuitBreaker()

    async def get_recent_commits(self, repo: str, branch: str = "main", count: int = 10) -> list[CommitInfo]:
        path = f"/repos/{repo}/commits"
        response = await self._breaker.call(
            lambda: self._client.get(path, params={"sha": branch, "per_page": count})
        )
        await self._handle_errors(response)
        payload = response.json()
        commits: list[CommitInfo] = []
        for item in payload:
            commits.append(
                CommitInfo(
                    sha=item["sha"],
                    message=item["commit"]["message"],
                    author=item["commit"]["author"]["name"],
                    timestamp=item["commit"]["author"]["date"],
                    url=item["html_url"],
                )
            )
        return commits

    async def get_commit_diff(self, repo: str, sha: str) -> DiffSummary:
        path = f"/repos/{repo}/commits/{sha}"
        response = await self._breaker.call(lambda: self._client.get(path))
        await self._handle_errors(response)
        payload = response.json()

        files_changed: list[FileChange] = []
        total_additions = 0
        total_deletions = 0
        has_dependency_change = False
        has_config_change = False

        for file in payload.get("files", []):
            filename = str(file.get("filename", ""))
            additions = int(file.get("additions", 0))
            deletions = int(file.get("deletions", 0))
            patch = file.get("patch")
            patch_text = str(patch)[:2000] if patch else None

            files_changed.append(
                FileChange(
                    filename=filename,
                    status=str(file.get("status", "modified")),
                    additions=additions,
                    deletions=deletions,
                    patch=patch_text,
                )
            )
            total_additions += additions
            total_deletions += deletions

            leaf = filename.split("/")[-1].lower()
            if leaf in DEPENDENCY_FILES:
                has_dependency_change = True
            if leaf in CONFIG_FILES:
                has_config_change = True

        return DiffSummary(
            commit_sha=sha,
            files_changed=files_changed,
            has_dependency_change=has_dependency_change,
            has_config_change=has_config_change,
            total_additions=total_additions,
            total_deletions=total_deletions,
        )

    async def get_file_content(self, repo: str, path: str, ref: str = "main") -> str:
        response = await self._breaker.call(
            lambda: self._client.get(f"/repos/{repo}/contents/{path}", params={"ref": ref})
        )
        await self._handle_errors(response)
        data = response.json()
        raw = data.get("content", "")
        return base64.b64decode(raw).decode("utf-8")

    async def close(self) -> None:
        await self._client.aclose()

    async def _handle_errors(self, response: httpx.Response) -> None:
        if response.status_code == 404:
            raise RepoNotFoundError(message="GitHub repository or resource not found")
        if response.status_code in {401, 403}:
            remaining = int(response.headers.get("X-RateLimit-Remaining", "1"))
            if remaining == 0:
                reset_ts = int(response.headers.get("X-RateLimit-Reset", "0"))
                wait_seconds = max(0, reset_ts - int(datetime.now(UTC).timestamp()))
                if wait_seconds > 0:
                    await asyncio.sleep(wait_seconds)
                    raise GitHubRateLimitError(
                        message="GitHub API rate limit exceeded",
                        details={"wait_seconds": wait_seconds},
                    )
            raise AuthenticationError(message="GitHub authentication failed")
        if response.status_code >= 400:
            raise GitHubError(
                message="GitHub API request failed",
                details={"status_code": response.status_code, "body": response.text[:500]},
            )
