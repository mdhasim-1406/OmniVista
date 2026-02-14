from __future__ import annotations

from dataclasses import dataclass

from src.schemas.github import DiffSummary


@dataclass
class DiffAnalysis:
    has_dependency_change: bool
    dependency_changes: list[str]
    has_config_change: bool
    config_changes: list[str]
    has_migration: bool
    hotspot_files: list[str]
    change_categories: list[str]
    risk_score: float


def analyze_diff(diff_summary: DiffSummary) -> DiffAnalysis:
    dependency_changes: list[str] = []
    config_changes: list[str] = []
    has_migration = False
    categories: set[str] = set()

    sorted_files = sorted(
        diff_summary.files_changed,
        key=lambda file: file.additions + file.deletions,
        reverse=True,
    )
    hotspot_files = [file.filename for file in sorted_files[:5]]

    for change in diff_summary.files_changed:
        lower = change.filename.lower()
        if lower.endswith(("requirements.txt", "pyproject.toml", "package.json", "go.mod", "cargo.toml")):
            dependency_changes.append(change.filename)
            categories.add("dependency")
        if lower.endswith((".env", "config.yaml", "config.yml", "docker-compose.yml", "nginx.conf")):
            config_changes.append(change.filename)
            categories.add("config")
        if "migration" in lower or "alembic" in lower:
            has_migration = True

        if "test" in lower:
            categories.add("test")
        elif "fix" in lower or "bug" in lower:
            categories.add("fix")
        elif "refactor" in lower:
            categories.add("refactor")
        else:
            categories.add("feature")

    file_count = len(diff_summary.files_changed)
    risk_score = 0.1
    if dependency_changes:
        risk_score += 0.2
    if config_changes:
        risk_score += 0.2
    risk_score += min(0.3, (file_count // 5) * 0.1)
    if has_migration:
        risk_score += 0.1

    return DiffAnalysis(
        has_dependency_change=bool(dependency_changes),
        dependency_changes=dependency_changes,
        has_config_change=bool(config_changes),
        config_changes=config_changes,
        has_migration=has_migration,
        hotspot_files=hotspot_files,
        change_categories=sorted(categories),
        risk_score=min(1.0, round(risk_score, 3)),
    )
