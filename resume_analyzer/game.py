"""'Resume Quest': skill levels and a small arrow-key game."""

import json
import re
from pathlib import Path

from .parser import count_skill_mentions
from .skills_db import display_name

# (minimum mentions, level name, stars)
LEVELS = [
    (5, "Expert", 4),
    (3, "Proficient", 3),
    (2, "Competent", 2),
    (0, "Novice", 1),
]


def skill_levels(text, skills):
    """Rate each skill by how strongly it shows up in the resume (mentions)."""
    result = {}
    for skill in skills:
        count = count_skill_mentions(text, skill)
        _, name, stars = next(row for row in LEVELS if count >= row[0])
        result[skill] = {"count": count, "level": name, "stars": stars}
    return result


TEMPLATE_FILE = Path(__file__).parent / "assets" / "game.html"


def build_game_html(name, levels, limit=10, contact=""):
    """HTML for the game; each coin is one skill from the resume."""
    ranked = sorted(levels.items(), key=lambda kv: -kv[1]["count"])[:limit]
    skills = [
        {"n": display_name(skill), "l": info["level"]}
        for skill, info in ranked
    ]
    payload = json.dumps(skills).replace("</", "<\\/")
    safe_name = re.sub(r"[^\w .'-]", "", (name or "PLAYER").upper())
    contact_link = "mailto:" + contact if contact else ""
    safe_contact = json.dumps(contact_link).replace("</", "<\\/")
    return (
        TEMPLATE_FILE.read_text(encoding="utf-8")
        .replace("__SKILLS__", payload)
        .replace("__NAME__", safe_name)
        .replace("__CONTACT__", safe_contact)
    )
