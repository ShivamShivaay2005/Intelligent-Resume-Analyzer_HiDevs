"""Finding the highest degree."""

from __future__ import annotations

import re

from ..models import EducationLevel
from ..sections import SectionMap, SectionSplitter


def _degrees(*names: str) -> str:
    """Match abbreviations with or without dots: B.Des, BDes, B. Des."""
    options = "|".join(
        r"\.?\s?".join(re.escape(part) for part in name.split())
        for name in names
    )
    return rf"\b(?:{options})\b"


_MS_PRODUCTS = (
    r"(?!\s*-?\s*(?:office|word|excel|power|sql|access|project|teams|azure"
    r"|paint|outlook|dos|visio|dynamics|windows))"
)
_EDU_PATTERNS = {
    EducationLevel.PHD: re.compile(
        _degrees("ph d", "d phil") + r"|\bdoctorate\b|\bdoctor of\b",
        re.IGNORECASE,
    ),
    EducationLevel.MASTER: re.compile(
        _degrees(
            "m tech",
            "m sc",
            "mba",
            "mca",
            "m com",
            "m des",
            "m ed",
            "m phil",
            "m arch",
            "m eng",
            "mfa",
            "m pharm",
            "pgdm",
        )
        + r"|\bm\.\s?[aes]\b|\bmaster['’]?s\b(?!\s+union)"
        r"|\bmaster\s+(?:of|in|degree)\b|\bpost[- ]?graduat(?:e|ion)\b",
        re.IGNORECASE,
    ),
    EducationLevel.BACHELOR: re.compile(
        _degrees(
            "b tech",
            "b sc",
            "bca",
            "b com",
            "b des",
            "b ed",
            "b arch",
            "b eng",
            "bba",
            "bfa",
            "bms",
            "b pharm",
            "mbbs",
            "ll b",
        )
        + r"|\bb\.\s?[aes]\b|\bbachelor",
        re.IGNORECASE,
    ),
    EducationLevel.DIPLOMA: re.compile(
        r"\bdiploma\b|\bpolytechnic\b", re.IGNORECASE
    ),
}
# Short forms without dots need capitals, and must not be a US state or a
# Microsoft product ("Boston, MA" or "MS Office").
_SHORT_DEGREES = {
    EducationLevel.MASTER: re.compile(
        rf"(?<!, )\b(?:MA|MS|ME)\b{_MS_PRODUCTS}"
    ),
    EducationLevel.BACHELOR: re.compile(r"(?<!, )\b(?:BA|BS|BE)\b"),
}


class EducationExtractor:
    """Finds the highest education level mentioned in a resume."""

    def __init__(self, splitter: SectionSplitter | None = None) -> None:
        self._splitter = splitter or SectionSplitter()

    def extract(
        self, text: str, sections: SectionMap | None = None
    ) -> EducationLevel:
        """Return the highest level, or NONE when nothing is recognised."""
        if sections is None:
            sections = self._splitter.split(text)
        education = sections.get("education", "")
        found = [EducationLevel.NONE]
        found += [
            level
            for level, pattern in _EDU_PATTERNS.items()
            if pattern.search(education or text)
        ]
        found += [
            level
            for level, pattern in _SHORT_DEGREES.items()
            if pattern.search(education)
        ]
        return max(found)
