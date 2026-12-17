"""Splitting resumes into short passages that can be searched."""

from __future__ import annotations

from dataclasses import dataclass

from ..models import Resume
from ..sections import SectionSplitter


@dataclass(frozen=True)
class Passage:
    """A short piece of one resume."""

    candidate_id: str
    candidate: str
    section: str
    text: str

    @property
    def search_text(self) -> str:
        """Text given to the model; the section adds useful context."""
        return f"{self.section}: {self.text}"


class ResumeChunker:
    """Groups lines into passages without mixing resume sections."""

    def __init__(
        self,
        max_words: int = 45,
        overlap_words: int = 10,
        splitter: SectionSplitter | None = None,
    ) -> None:
        if not 0 <= overlap_words < max_words:
            raise ValueError("overlap_words must be smaller than max_words")
        self._max_words = max_words
        self._overlap = overlap_words
        self._splitter = splitter or SectionSplitter()

    def split(
        self, candidate_id: str, resume: Resume, text: str
    ) -> list[Passage]:
        """Return the passages of one resume, without contact details."""
        passages = []
        for section, content in self._splitter.split(text).items():
            lines = [
                " ".join(line.split())
                for line in content.splitlines()
                if line.strip() and not self._is_contact(line, resume)
            ]
            title = "Profile" if section == "header" else section
            passages += [
                Passage(
                    candidate_id,
                    resume.name or resume.file,
                    title.replace("_", " ").capitalize(),
                    chunk,
                )
                for chunk in self._chunks(lines)
            ]
        return passages

    @staticmethod
    def _is_contact(line: str, resume: Resume) -> bool:
        """True for lines that hold the name, email or phone number."""
        lowered = line.lower()
        details = (resume.email, resume.phone, resume.name)
        return any(item and item.lower() in lowered for item in details)

    def _chunks(self, lines: list[str]) -> list[str]:
        """Join short lines and cut long ones, keeping some overlap."""
        chunks: list[str] = []
        current: list[str] = []
        for line in lines:
            words = line.split()
            if current and len(current) + len(words) > self._max_words:
                chunks.append(" ".join(current))
                current = []
            while len(words) > self._max_words:
                chunks.append(" ".join(words[: self._max_words]))
                words = words[self._max_words - self._overlap :]
            current += words
        if current:
            chunks.append(" ".join(current))
        return chunks
