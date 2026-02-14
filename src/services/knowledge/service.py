from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from src.services.knowledge.vector_store import VectorStore


@dataclass
class SimilarIncident:
    incident_id: str
    similarity_score: float
    root_cause: str
    fix_applied: str
    was_verified: bool


@dataclass
class ErrorPattern:
    category: str
    count: int


class KnowledgeService:
    def __init__(self, vector_store: VectorStore, resolution_repo) -> None:
        self._store = vector_store
        self._resolution_repo = resolution_repo

    async def search_similar(
        self,
        raw_error: str,
        classification: dict | None,
        limit: int = 5,
    ) -> list[SimilarIncident]:
        query = raw_error
        if classification:
            query = f"{raw_error}\nclassification={classification}"
        results = await self._store.search(query=query, n_results=limit)

        mapped: list[SimilarIncident] = []
        for item in results:
            similarity = max(0.0, min(1.0, 1.0 - item.distance))
            mapped.append(
                SimilarIncident(
                    incident_id=str(item.metadata.get("incident_id", item.id)),
                    similarity_score=similarity,
                    root_cause=str(item.metadata.get("root_cause", "")),
                    fix_applied=str(item.metadata.get("fix_applied", "")),
                    was_verified=bool(item.metadata.get("was_verified", False)),
                )
            )
        return mapped

    async def store_resolution(
        self,
        incident_id: UUID,
        raw_error: str,
        root_cause: str,
        fix_applied: str,
        classification: dict,
    ) -> None:
        combined = f"{raw_error} | {root_cause}"
        await self._store.add(
            id=str(incident_id),
            text=combined,
            metadata={
                "incident_id": str(incident_id),
                "classification": classification,
                "root_cause": root_cause,
                "fix_applied": fix_applied,
                "was_verified": False,
            },
        )

    async def get_patterns(self, limit: int = 10) -> list[ErrorPattern]:
        # Simplest implementation choice: patterns are derived from unindexed resolutions while full analytics are added later.
        resolutions = await self._resolution_repo.get_unindexed()
        buckets: dict[str, int] = {}
        for resolution in resolutions:
            key = (resolution.fix_category or "unknown").lower()
            buckets[key] = buckets.get(key, 0) + 1
        ranked = sorted(buckets.items(), key=lambda item: item[1], reverse=True)[:limit]
        return [ErrorPattern(category=category, count=count) for category, count in ranked]
