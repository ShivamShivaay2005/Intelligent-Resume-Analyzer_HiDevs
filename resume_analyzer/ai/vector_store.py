"""Storing passages and finding the ones closest to a question."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import uuid4

from ..errors import AiUnavailableError
from .chunking import Passage
from .embeddings import Vector

if TYPE_CHECKING:
    from chromadb.api.types import Where


@dataclass(frozen=True)
class Evidence:
    """A passage with its similarity to the question (1 is identical)."""

    passage: Passage
    similarity: float


class VectorStore(ABC):
    """Base class for places that keep passages and their vectors."""

    @abstractmethod
    def add(
        self, passages: Sequence[Passage], vectors: Sequence[Vector]
    ) -> None:
        """Store passages with their vectors."""

    @abstractmethod
    def search(
        self, vector: Vector, limit: int, candidate_id: str | None = None
    ) -> list[Evidence]:
        """Return the closest passages, best first."""


class ChromaStore(VectorStore):
    """Keeps passages in a Chroma collection in memory, never on disk."""

    def __init__(self) -> None:
        try:
            import chromadb
            from chromadb.config import Settings

            client = chromadb.EphemeralClient(
                Settings(anonymized_telemetry=False)
            )
            self._collection = client.create_collection(
                f"resumes-{uuid4().hex}",
                metadata={"hnsw:space": "cosine"},
                embedding_function=None,
            )
        except Exception as exc:  # missing or mismatched packages
            raise AiUnavailableError(
                "The AI search packages are missing or do not fit together. "
                "Run: python -m pip install --upgrade -r requirements.txt"
            ) from exc
        self._passages: dict[str, Passage] = {}

    def add(
        self, passages: Sequence[Passage], vectors: Sequence[Vector]
    ) -> None:
        """Store passages with their vectors."""
        if not passages:
            return
        start = len(self._passages)
        new = {str(start + i): item for i, item in enumerate(passages)}
        rows: list[Sequence[float] | Sequence[int]] = list(vectors)
        self._collection.add(
            ids=list(new),
            embeddings=rows,
            metadatas=[{"candidate_id": p.candidate_id} for p in passages],
        )
        self._passages.update(new)

    def search(
        self, vector: Vector, limit: int, candidate_id: str | None = None
    ) -> list[Evidence]:
        """Return the closest passages, best first."""
        available = sum(
            candidate_id in (None, passage.candidate_id)
            for passage in self._passages.values()
        )
        if not available:
            return []
        where: Where | None = (
            {"candidate_id": candidate_id} if candidate_id else None
        )
        found = self._collection.query(
            query_embeddings=vector,
            n_results=min(limit, available),
            where=where,
            include=["distances"],
        )
        distances = found["distances"] or [[]]
        return [
            Evidence(self._passages[key], round(1 - distance, 3))
            for key, distance in zip(
                found["ids"][0], distances[0], strict=True
            )
        ]
