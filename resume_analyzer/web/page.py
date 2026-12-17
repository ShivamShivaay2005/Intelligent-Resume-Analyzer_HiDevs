"""The page header and the three tabs."""

from __future__ import annotations

import streamlit as st

from .assistant import AssistantView
from .checker import CheckerView
from .components import View, load_css, show_html
from .quest import QuestView
from .recruiter import RecruiterView

HEADINGS = (
    (
        '<div id="resume-upload" class="section-heading"><div><span'
        ' class="eyebrow">01 / YOUR RESUME</span><h2>Get a clear, useful'
        " review</h2><p>Upload a resume and add a job description to find"
        ' keyword gaps.</p></div><span class="section-note">PDF · DOCX ·'
        " TXT</span></div>"
    ),
    (
        '<div class="section-heading"><div><span class="eyebrow">02 / FOR'
        " HIRING TEAMS</span><h2>Compare candidates with a consistent"
        " rubric</h2><p>Set role requirements, then review a ranked"
        " shortlist.</p></div></div>"
    ),
    (
        '<div class="section-heading"><div><span class="eyebrow">03 / SEARCH'
        " BY MEANING</span><h2>Ask about your candidates</h2><p>Find relevant"
        " experience even when a resume uses different words."
        "</p></div></div>"
    ),
    (
        '<div class="section-heading"><div><span class="eyebrow">04 /'
        " INTERACTIVE FEATURE</span><h2>Explore your skill map</h2><p>Play"
        " a short keyboard-controlled quest built from resume"
        " mentions.</p></div></div>"
    ),
)


class WebApp:
    """Puts the views together on one page."""

    def __init__(self) -> None:
        self._tabs: dict[str, View] = {
            "Resume checker": CheckerView(),
            "Recruiter mode": RecruiterView(),
            "AI assistant": AssistantView(),
            "Skill quest": QuestView(),
        }

    def run(self) -> None:
        """Draw the whole page."""
        st.set_page_config(
            page_title="Resume Lab | Resume Analyzer",
            page_icon="📄",
            layout="wide",
        )
        load_css("product.css")
        self._show_header()
        tabs = st.tabs(list(self._tabs))
        for tab, heading, view in zip(
            tabs, HEADINGS, self._tabs.values(), strict=True
        ):
            with tab:
                show_html(heading)
                view.render()

    @staticmethod
    def _show_header() -> None:
        """Draw the header, introduction and key facts."""
        show_html(
            '<div class="app-header"><div class="app-logo">R</div>'
            '<span class="app-brand">RESUME LAB</span>'
            '<span class="app-kicker">A SMARTER WAY TO PREPARE</span>'
            '<span class="local-pill"><i></i>PRIVATE BY DESIGN</span></div>',
        )
        show_html(
            '<section class="product-hero"><div class="hero-copy"><div'
            ' class="hero-eyebrow">CAREER TOOLKIT · RESUME REVIEW</div><h1>A'
            " clearer path to your <span>next role.</span></h1><p>See what is"
            " working, spot the gaps, and get practical next steps before you"
            " apply. Your resume is analyzed on this device.</p><div"
            ' class="hero-tags"><span class="hero-tag">15 quality'
            ' checks</span><span class="hero-tag">Job keyword'
            ' matching</span><span class="hero-tag">Actionable'
            ' feedback</span></div><div class="hero-actions"><a'
            ' class="hero-cta" href="#resume-upload">Start my free review'
            ' <span>→</span></a><span class="hero-quiet">No account needed ·'
            ' Runs locally</span></div></div><div class="workflow-card"><div'
            ' class="workflow-title">Your review, in three steps</div><div'
            ' class="workflow-step"><b>01</b><span>Add a resume<small>PDF,'
            " DOCX or TXT</small></span></div><div"
            ' class="workflow-step"><b>02</b><span>Review the score<small>See'
            " strengths and gaps</small></span></div><div"
            ' class="workflow-step"><b>03</b><span>Make your next'
            " move<small>Use a focused fix"
            " list</small></span></div></div></section>",
        )
        show_html(
            '<div class="proof-strip"><div'
            ' class="proof-item"><b>15</b><span>resume checks</span></div><div'
            ' class="proof-item"><b>4</b><span>review'
            " categories</span></div><div"
            ' class="proof-item"><b>4</b><span>tools in one'
            " app</span></div><div"
            ' class="proof-item"><b>Local</b><span>analysis'
            " session</span></div></div>",
        )
        show_html('<div class="arcade-rule"></div>')
