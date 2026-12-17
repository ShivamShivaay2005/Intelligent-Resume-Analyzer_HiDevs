"""The editable application kit and LinkedIn suggestions."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

import streamlit as st

from ..application_kit import (
    ApplicationKit,
    ApplicationKitBuilder,
    CareerStage,
)
from ..exporters import DocxExporter, KitExporter, PdfExporter, TextExporter
from ..linkedin import LinkedInAdvisor
from ..models import MatchResult, Resume
from .components import LoadedResume, pills, show_html

SUMMARY_KEY = "application_summary_edit"
DRAFT_KEY = "application_resume_edit"
LETTER_KEY = "application_letter_edit"
SYNCED_KEY = "application_summary_synced"
SOURCE_KEY = "application_kit_source"


@dataclass(frozen=True)
class Target:
    """What the user is applying for."""

    role: str = ""
    company: str = ""
    career_stage: CareerStage = CareerStage.EARLY
    job_description: str = ""


class ApplicationKitSection:
    """Shows the drafts, keeps the user's edits and offers downloads."""

    def __init__(
        self,
        builder: ApplicationKitBuilder | None = None,
        exporters: Sequence[KitExporter] | None = None,
    ) -> None:
        self._builder = builder or ApplicationKitBuilder()
        self._exporters = exporters or (
            TextExporter(),
            DocxExporter(),
            PdfExporter(),
        )

    def render(
        self, loaded: LoadedResume, match: MatchResult | None, target: Target
    ) -> None:
        """Draw the whole section."""
        show_html(
            '<div class="section-heading"><div><span class="eyebrow">NEXT'
            " STEP / APPLICATION KIT</span><h2>Tailor your materials for this"
            " role</h2><p>Get a resume summary starter, keyword priorities,"
            ' and a cover letter draft.</p></div><span class="section-note">'
            "LOCAL DRAFTS · EDIT BEFORE USING</span></div>"
        )
        st.caption(
            "Drafts use only details found in your resume and leave"
            " placeholders for anything that needs your input. No external AI"
            " service is used."
        )
        kit = self._builder.build(
            loaded.resume,
            loaded.text,
            target.role,
            target.company,
            target.career_stage,
            match,
        )
        source = (loaded, target)
        if st.session_state.get(SOURCE_KEY) != source:
            # New resume or role: replace the old drafts.
            st.session_state[SOURCE_KEY] = source
            st.session_state[DRAFT_KEY] = kit.resume_draft
            st.session_state[SUMMARY_KEY] = kit.summary
            st.session_state[SYNCED_KEY] = kit.summary
            st.session_state[LETTER_KEY] = kit.letter
        self._show_coverage(kit, target)
        self._show_downloads(self._edit(kit))

    @staticmethod
    def _show_coverage(kit: ApplicationKit, target: Target) -> None:
        """Compare the resume with the job description."""
        if kit.coverage is not None:
            st.metric("Recognized job-skill coverage", f"{kit.coverage}%")
            st.caption(
                "This compares known skills found in your resume with known"
                " skills found in the job description. It is not a hiring"
                " prediction."
            )
            show_html("**Matched skills**<br>" + pills(kit.matched, "ok"))
            if kit.missing:
                show_html(
                    "**Not found in the resume**<br>"
                    + pills(kit.missing, "miss")
                )
        elif target.job_description.strip():
            st.info(
                "No recognized skills were found in the job description."
                " Review its requirements manually and use the drafts as a"
                " starting point."
            )
        st.info(kit.section_order)

    @staticmethod
    def _sync_summary(summary: str) -> None:
        """Copy an edited summary into the resume draft."""
        previous = st.session_state[SYNCED_KEY]
        if summary == previous:
            return
        draft = st.session_state[DRAFT_KEY]
        st.session_state[DRAFT_KEY] = draft.replace(previous, summary, 1)
        st.session_state[SYNCED_KEY] = summary

    def _edit(self, kit: ApplicationKit) -> ApplicationKit:
        """Show the text boxes and return the kit with the edits."""
        summary = st.text_area(
            "Editable resume summary starter", key=SUMMARY_KEY, height=110
        )
        self._sync_summary(summary)
        draft = st.text_area(
            "Editable ATS-friendly resume draft", key=DRAFT_KEY, height=360
        )
        st.download_button(
            "Download resume draft (.txt)",
            draft,
            file_name="tailored_resume_draft.txt",
            width="stretch",
        )
        letter = st.text_area(
            "Editable cover letter starter", key=LETTER_KEY, height=240
        )
        st.markdown("**Achievement bullet framework**")
        st.code(kit.bullet_template, language=None)
        with st.expander("Interview preparation prompts"):
            for prompt in kit.interview_prompts:
                st.markdown(f"- {prompt}")
        return replace(kit, summary=summary, letter=letter, resume_draft=draft)

    def _show_downloads(self, kit: ApplicationKit) -> None:
        """Offer the kit in every format."""
        st.markdown("**Download the full application kit**")
        columns = st.columns(len(self._exporters))
        for column, exporter in zip(columns, self._exporters, strict=True):
            column.download_button(
                f"Full kit · {exporter.label}",
                exporter.export(kit),
                file_name=f"application_kit.{exporter.extension}",
                mime=exporter.mime,
                width="stretch",
            )


class LinkedInSection:
    """Shows LinkedIn profile suggestions."""

    def __init__(self, advisor: LinkedInAdvisor | None = None) -> None:
        self._advisor = advisor or LinkedInAdvisor()

    def render(self, resume: Resume) -> None:
        """Draw the three tabs of suggestions."""
        tips = self._advisor.suggest(resume)
        st.subheader("LinkedIn boost")
        st.caption(
            "Drafts use only skills found in your resume. Fill the [brackets]"
            " yourself and keep everything true."
        )
        headline, about, todo = st.tabs(
            ["Headline ideas", "About section", "Profile checklist"]
        )
        with headline:
            for text in tips.headlines:
                st.code(text, language=None)
        with about:
            st.code(tips.about, language=None)
            show_html("**Skills to pin:** " + pills(tips.skills, "ok"))
            st.write(" ".join(tips.hashtags))
        with todo:
            for number, item in enumerate(tips.checklist):
                st.checkbox(item, key=f"li_{number}")
