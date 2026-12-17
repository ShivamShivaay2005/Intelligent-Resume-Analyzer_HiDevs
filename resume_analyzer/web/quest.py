"""Skill quest: the game and the skill levels behind it."""

from __future__ import annotations

from html import escape

import streamlit as st

from ..game import LEVELS, SkillQuest
from ..parser import ResumeParser
from .checker import RESUME_KEY
from .components import (
    SAMPLE_RESUME,
    LoadedResume,
    View,
    load_css,
    show_html,
    show_page,
)


class QuestView(View):
    """Turns the resume's skills into a small keyboard game."""

    def __init__(self) -> None:
        self._parser = ResumeParser()
        self._quest = SkillQuest()

    def render(self) -> None:
        """Draw the game, then the skill levels."""
        load_css("pixel.css")
        loaded = self._choose_resume()
        self._show_guide()
        levels = self._quest.levels(loaded.text, loaded.resume.skills)
        name, email = loaded.resume.name, loaded.resume.email
        show_page(self._quest.build_html(name, levels, email), height=560)
        show_html(
            '<div class="px"><div class="px-title"><small>STAGE 01 / SKILL'
            f" MAP</small>{escape(name or 'PLAYER')} · SKILL"
            " LOADOUT</div></div>"
        )
        legend = "".join(
            f'<span class="px-chip">{level}<b>{self._stars(stars)}</b></span>'
            for _, level, stars in reversed(LEVELS)
        )
        show_html(f'<div class="px">{legend}</div>')
        st.caption(
            "Skill levels reflect mentions in the resume. They are not a"
            " skill test."
        )
        chips = "".join(
            f'<span class="px-chip">{escape(item.skill.upper())}'
            f"<b>{self._stars(item.stars)}</b>{item.level}</span>"
            for item in levels
        )
        show_html(f'<div class="px">{chips}</div>')
        link = escape(f"mailto:{email}" if email else "#", quote=True)
        show_html(
            f'<div class="px"><a class="px-btn" href="{link}">HIRE THIS'
            " PLAYER</a></div>"
        )

    @staticmethod
    def _stars(count: int) -> str:
        """Return filled and empty stars, four in total."""
        return "★" * count + "☆" * (4 - count)

    def _choose_resume(self) -> LoadedResume:
        """Use the checked resume, or the sample when there is none."""
        loaded: LoadedResume | None = st.session_state.get(RESUME_KEY)
        sample = st.checkbox(
            "Play with a sample resume instead", value=loaded is None
        )
        if loaded is not None and not sample:
            return loaded
        text = self._parser.reader.read(SAMPLE_RESUME)
        return LoadedResume(
            text, self._parser.parse_text(text, SAMPLE_RESUME.name)
        )

    @staticmethod
    def _show_guide() -> None:
        """Draw the button that opens the level guide."""
        column, _ = st.columns([1.25, 4])
        is_open = bool(st.session_state.get("quest_guide_open", False))
        if column.button("★ Skill level guide", key="quest_skill_guide"):
            is_open = not is_open
            st.session_state["quest_guide_open"] = is_open
        if is_open:
            show_html(
                '<div class="guide-panel"><b>Skill mentions in the'
                " resume</b><br>★ Novice: 0–1 · ★★ Competent: 2 · ★★★"
                " Proficient: 3–4 · ★★★★ Expert: 5+</div>"
            )
