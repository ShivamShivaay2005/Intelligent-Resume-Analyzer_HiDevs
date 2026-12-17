"""Small stand-ins, so tests need no downloads or internet."""

from collections.abc import Sequence

from resume_analyzer.ai.embeddings import Embedder, Vector
from resume_analyzer.ai.llm import LanguageModel

TOPICS = (
    ("machine", "learning", "classifiers", "predict"),
    ("sql", "queries", "database"),
    ("docker", "containers"),
)


class FakeEmbedder(Embedder):
    """Texts about the same topic get the same vector."""

    def embed(self, texts: Sequence[str]) -> list[Vector]:
        return [self._vector(text.lower()) for text in texts]

    @staticmethod
    def _vector(text: str) -> Vector:
        hits = [float(any(w in text for w in topic)) for topic in TOPICS]
        vector = [*hits, 0.0 if any(hits) else 1.0]
        length = sum(value**2 for value in vector) ** 0.5
        return [value / length for value in vector]


class FakeModel(LanguageModel):
    """Remembers what it was sent and gives a fixed reply."""

    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.sent = ""

    def complete(self, instructions: str, message: str) -> str:
        self.sent = message
        return self.reply
