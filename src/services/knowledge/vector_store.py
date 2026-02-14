from __future__ import annotations

import asyncio
from dataclasses import dataclass

import chromadb


@dataclass
class SearchResult:
    id: str
    text: str
    metadata: dict
    distance: float


class VectorStore:
    def __init__(self, persist_dir: str, collection_name: str = "fix_history") -> None:
        self._client = chromadb.PersistentClient(path=persist_dir)
        self._collection = self._client.get_or_create_collection(name=collection_name)

    async def add(self, id: str, text: str, metadata: dict) -> None:
        await asyncio.to_thread(self._collection.add, ids=[id], documents=[text], metadatas=[metadata])

    async def search(self, query: str, n_results: int = 5, where: dict | None = None) -> list[SearchResult]:
        kwargs = {"query_texts": [query], "n_results": n_results}
        if where is not None:
            kwargs["where"] = where
        response = await asyncio.to_thread(self._collection.query, **kwargs)

        ids = response.get("ids", [[]])[0]
        docs = response.get("documents", [[]])[0]
        metas = response.get("metadatas", [[]])[0]
        dists = response.get("distances", [[]])[0]
        return [
            SearchResult(id=item_id, text=text, metadata=meta or {}, distance=float(dist))
            for item_id, text, meta, dist in zip(ids, docs, metas, dists, strict=False)
        ]

    async def delete(self, id: str) -> None:
        await asyncio.to_thread(self._collection.delete, ids=[id])

    async def count(self) -> int:
        return int(await asyncio.to_thread(self._collection.count))
