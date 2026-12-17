"""Resume parsing: combines the reader and the extractors."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from pathlib import Path

from .extractors import (
    ContactExtractor,
    EducationExtractor,
    ExperienceExtractor,
    SkillExtractor,
)
from .models import EducationLevel, Resume
from .readers import ResumeReader
from .sections import SectionSplitter


class ResumeParser:
    """Turns a resume file or its text into a Resume object."""

    def __init__(
        self,
        reader: ResumeReader | None = None,
        today: date | None = None,
    ) -> None:
        self.reader = reader or ResumeReader()
        self._splitter = SectionSplitter()
        self._contact = ContactExtractor(self._splitter)
        self._skills = SkillExtractor(self._splitter)
        self._experience = ExperienceExtractor(self._splitter, today)
        self._education = EducationExtractor(self._splitter)

    def parse_file(
        self, path: str | Path, extra_skills: Iterable[str] = ()
    ) -> Resume:
        """Read a resume file and return its details."""
        path = Path(path)
        return self.parse_text(self.reader.read(path), path.name, extra_skills)

    def parse_text(
        self,
        text: str,
        source_name: str = "resume",
        extra_skills: Iterable[str] = (),
    ) -> Resume:
        """Return the details found in raw resume text.

        Pass the job's skills as extra_skills so that skills missing from
        the built-in list are still found.
        """
        sections = self._splitter.split(text)
        email = self._contact.email(text)
        written_name = self._contact.written_name(text, email)
        name = written_name or self._contact.name(text, email)
        skills = self._skills.extract(text, extra_skills, sections)
        years = self._experience.extract(text, sections)
        education = self._education.extract(text, sections)
        notes = {
            "Could not find the candidate's name.": not name,
            "The name was guessed from the email address.": (
                bool(name) and not written_name
            ),
            "Could not find an email address.": not email,
            "No known skills were found.": not skills,
            "No work experience dates were found.": not years,
            "No degree or diploma was recognised.": (
                education is EducationLevel.NONE
            ),
        }
        return Resume(
            file=source_name,
            name=name,
            email=email,
            phone=self._contact.phone(text),
            skills=skills,
            experience_years=years,
            education=education,
            warnings=tuple(note for note, applies in notes.items() if applies),
        )
