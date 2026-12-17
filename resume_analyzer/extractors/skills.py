"""Finding skills, including ones that are also everyday words."""

from __future__ import annotations

import re
from collections.abc import Iterable

from ..sections import SectionMap, SectionSplitter
from ..skills_db import ALIAS_TO_SKILL, AMBIGUOUS_WORDS, normalize_skill

_SKILL_LINE_RE = re.compile(
    r"^\W*(?:[\w&/ ]+\s)?(?:skills?|tools|technologies|languages|frameworks"
    r"|tech stack|software)\s*:\s*(.+)$",
    re.IGNORECASE | re.MULTILINE,
)


def _skill_pattern(words: str, ignore_case: bool = True) -> re.Pattern[str]:
    """Whole-word pattern; spaces and hyphens are interchangeable."""
    body = r"[\s-]+".join(
        re.escape(part) for part in re.split(r"[\s-]+", words)
    )
    flags = re.IGNORECASE if ignore_case else re.RegexFlag(0)
    return re.compile(rf"(?<![\w+#.]){body}(?![\w+#])", flags)


def _build_alias_patterns() -> dict[str, list[re.Pattern[str]]]:
    """Prepare the search patterns for every known skill."""
    patterns: dict[str, list[re.Pattern[str]]] = {}
    for alias, skill in ALIAS_TO_SKILL.items():
        found = patterns.setdefault(skill, [])
        if alias not in AMBIGUOUS_WORDS:
            found.append(_skill_pattern(alias))
            continue
        for form in AMBIGUOUS_WORDS[alias]:
            # "Excel at", "Rest of" and "React to" are ordinary English.
            pattern = _skill_pattern(form, ignore_case=False).pattern
            found.append(re.compile(pattern + r"(?!\s+(?:at|of|to|in)\b)"))
    return patterns


_ALIAS_PATTERNS = _build_alias_patterns()


class SkillExtractor:
    """Finds known skills and any extra skills that a job asks for."""

    def __init__(self, splitter: SectionSplitter | None = None) -> None:
        self._splitter = splitter or SectionSplitter()

    def count_mentions(self, text: str, skill: str) -> int:
        """Count how often a skill (or another spelling) is mentioned."""
        patterns = _ALIAS_PATTERNS.get(skill) or [_skill_pattern(skill)]
        return sum(len(pattern.findall(text)) for pattern in patterns)

    def extract(
        self,
        text: str,
        extra_skills: Iterable[str] = (),
        sections: SectionMap | None = None,
    ) -> tuple[str, ...]:
        """Return the skills found, in alphabetical order."""
        found = {
            skill
            for skill, patterns in _ALIAS_PATTERNS.items()
            if any(pattern.search(text) for pattern in patterns)
        }
        listed = self._listed_items(text, sections)
        found.update(
            ALIAS_TO_SKILL[word] for word in AMBIGUOUS_WORDS if word in listed
        )
        for skill in map(normalize_skill, extra_skills):
            if not skill or skill in ALIAS_TO_SKILL:
                continue
            if _skill_pattern(skill).search(text):
                found.add(skill)
        return tuple(sorted(found))

    def _listed_items(
        self, text: str, sections: SectionMap | None
    ) -> set[str]:
        """Entries from the skills section and 'Skills: ...' lines."""
        if sections is None:
            sections = self._splitter.split(text)
        blocks = [sections.get("skills", ""), sections.get("languages", "")]
        blocks += _SKILL_LINE_RE.findall(text)
        items: set[str] = set()
        for line in "\n".join(blocks).splitlines():
            line = line.split(":", 1)[-1]  # "Languages: C, Java" -> "C, Java"
            for item in re.split(r"[,;|/•·\t()]|\s+(?:and|&)\s+", line):
                items.add(item.strip(" .*-–▪").lower())
        return items
