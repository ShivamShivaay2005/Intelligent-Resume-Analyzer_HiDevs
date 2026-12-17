"""'Resume Quest': skill levels and a small arrow-key game."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from .extractors import SkillExtractor
from .skills_db import display_name

TEMPLATE_FILE = Path(__file__).parent / "assets" / "game.html"
# (minimum mentions, level name, stars)
LEVELS = [
    (5, "Expert", 4),
    (3, "Proficient", 3),
    (2, "Competent", 2),
    (0, "Novice", 1),
]


@dataclass(frozen=True)
class SkillLevel:
    """How strongly one skill shows up in the resume."""

    skill: str
    count: int
    level: str
    stars: int


class SkillQuest:
    """Rates skills by mentions and builds the game from them."""

    def __init__(self, extractor: SkillExtractor | None = None) -> None:
        self._extractor = extractor or SkillExtractor()

    def levels(self, text: str, skills: Iterable[str]) -> list[SkillLevel]:
        """Rate each skill, most mentioned first."""
        rated = []
        for skill in skills:
            count = self._extractor.count_mentions(text, skill)
            _, name, stars = next(row for row in LEVELS if count >= row[0])
            rated.append(SkillLevel(skill, count, name, stars))
        return sorted(rated, key=lambda item: -item.count)

    def build_html(
        self,
        name: str | None,
        levels: Sequence[SkillLevel],
        contact: str | None = None,
        limit: int = 10,
    ) -> str:
        """HTML for the game; each coin is one skill from the resume."""
        coins = [
            {"n": display_name(item.skill), "l": item.level}
            for item in levels[:limit]
        ]
        link = f"mailto:{contact}" if contact else ""
        player = re.sub(r"[^\w .'-]", "", (name or "PLAYER").upper())
        return (
            TEMPLATE_FILE.read_text(encoding="utf-8")
            .replace("__SKILLS__", self._script_value(coins))
            .replace("__NAME__", player)
            .replace("__CONTACT__", self._script_value(link))
        )

    @staticmethod
    def _script_value(value: object) -> str:
        """JSON that cannot close the surrounding script tag."""
        return json.dumps(value).replace("</", "<\\/")
