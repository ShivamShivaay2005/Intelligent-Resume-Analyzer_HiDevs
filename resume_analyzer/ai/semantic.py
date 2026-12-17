"""Finding related experience for skills the keyword search missed."""

from __future__ import annotations

from dataclasses import dataclass

from ..service import ScreenedCandidate
from ..skills_db import display_name
from .index import ResumeIndex
from .vector_store import Evidence

# Below this, a passage is usually about something else. The value is
# checked against labelled examples in evaluation/run.py.
RELATED_THRESHOLD = 0.35


@dataclass(frozen=True)
class RelatedSkill:
    """A missing skill with the resume passage closest to it."""

    skill: str
    evidence: Evidence


class SemanticMatcher:
    """Looks for evidence that uses different words than the job."""

    def __init__(
        self, index: ResumeIndex, threshold: float = RELATED_THRESHOLD
    ) -> None:
        self._index = index
        self._threshold = threshold

    @staticmethod
    def query_for(skill: str) -> str:
        """Phrase a skill as something a resume might say."""
        return f"Experience with {display_name(skill)}"

    def related(self, candidate: ScreenedCandidate) -> list[RelatedSkill]:
        """Return possible evidence for missing skills, strongest first.

        The score is not changed: related experience is a reason to ask the
        candidate about a skill, not proof that they have it.
        """
        missing = candidate.result.missing
        if not missing:
            return []
        searches = self._index.search_many(
            [self.query_for(skill) for skill in missing],
            limit=1,
            candidate_id=candidate.candidate_id,
        )
        found = [
            RelatedSkill(skill, evidence[0])
            for skill, evidence in zip(missing, searches, strict=True)
            if evidence and evidence[0].similarity >= self._threshold
        ]
        return sorted(found, key=lambda item: -item.evidence.similarity)
