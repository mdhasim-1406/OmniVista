from __future__ import annotations

from src.utils.text import truncate_middle


class ContextEngine:
    def build_context_summary(
        self,
        commits: list[dict[str, object]],
        similar_incidents: list[dict[str, object]],
        classification: dict[str, object] | None,
        metadata: dict[str, object],
    ) -> str:
        parts = ["## Classification", str(classification or {})]
        parts.append("## Commits")
        for commit in commits:
            parts.append(f"- {commit.get('sha')}: risk={commit.get('risk_score')} message={commit.get('message')}")
        parts.append("## Similar Incidents")
        for item in similar_incidents:
            parts.append(
                f"- incident={item.get('incident_id')} score={item.get('similarity_score')} fix={item.get('fix_applied')}"
            )
        parts.append("## Metadata")
        parts.append(str(metadata))

        summary = "\n".join(parts)
        return truncate_middle(summary, 12000)
