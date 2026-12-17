"""A searchable index of every screened resume."""

from __future__ import annotations

from collections.abc import Sequence

from ..service import ScreenedCandidate
from .chunking import ResumeChunker
from .embeddings import Embedder, MiniLmEmbedder
from .vector_store import ChromaStore, Evidence, VectorStore


class ResumeIndex:
    """Splits, embeds and stores resumes, then answers searches."""

    def __init__(
        self,
        embedder: Embedder | None = None,
        store: VectorStore | None = None,
        chunker: ResumeChunker | None = None,
    ) -> None:
        self._embedder = embedder or MiniLmEmbedder()
        self._store = store or ChromaStore()
        self._chunker = chunker or ResumeChunker()

    def add(self, candidates: Sequence[ScreenedCandidate]) -> None:
        """Add screened candidates; each needs its own candidate_id."""
        passages = [
            passage
            for item in candidates
            for passage in self._chunker.split(
                item.candidate_id, item.resume, item.text
            )
        ]
        vectors = self._embedder.embed([p.search_text for p in passages])
        self._store.add(passages, vectors)

    def search(
        self, query: str, limit: int = 5, candidate_id: str | None = None
    ) -> list[Evidence]:
        """Return the passages closest in meaning to the query."""
        return self.search_many([query], limit, candidate_id)[0]

    def search_many(
        self,
        queries: Sequence[str],
        limit: int = 5,
        candidate_id: str | None = None,
    ) -> list[list[Evidence]]:
        """Run several searches, embedding all the queries together."""
        return [
            self._store.search(vector, limit, candidate_id)
            for vector in self._embedder.embed(queries)
        ]
