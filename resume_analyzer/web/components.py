"""Small building blocks shared by every page of the web interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass
from html import escape
from pathlib import Path

import streamlit as st

from ..models import Resume

PACKAGE = Path(__file__).resolve().parent.parent
ASSETS = PACKAGE / "assets"
SAMPLES = PACKAGE.parent / "sample_data" / "resumes"
SAMPLE_RESUME = SAMPLES / "priya_sharma.txt"


@dataclass(frozen=True)
class LoadedResume:
    """The resume being checked, kept between page refreshes."""

    text: str
    resume: Resume


class View(ABC):
    """One tab of the app."""

    @abstractmethod
    def render(self) -> None:
        """Draw the tab."""


def show_html(html: str) -> None:
    """Show trusted HTML; user text must be escaped first."""
    st.markdown(html, unsafe_allow_html=True)


def show_page(html: str, height: int) -> None:
    """Show a complete HTML page, such as the game, inside the app."""
    if hasattr(st, "iframe"):
        st.iframe(html, height=height)
        return
    # Streamlit versions before 1.56 do not have st.iframe.
    from streamlit.components.v1 import html as show_component

    show_component(html, height=height)


def load_css(filename: str) -> None:
    """Add one of the style sheets to the page."""
    css = (ASSETS / filename).read_text(encoding="utf-8")
    show_html(f"<style>{css}</style>")


def pills(items: Iterable[str], css_class: str) -> str:
    """Return skill tags as HTML."""
    tags = "".join(
        f'<span class="pill {css_class}">{escape(item)}</span>'
        for item in items
    )
    return tags or '<span class="meta">None</span>'


def split_list(text: str) -> list[str]:
    """Turn comma-separated text into a clean list."""
    return [item.strip() for item in text.split(",") if item.strip()]
