"""Resume checker: health checks, fix list and extras."""

from __future__ import annotations

import tempfile
from pathlib import Path

import streamlit as st

from ..application_kit import CareerStage
from ..charts import ChartFactory
from ..checks import CheckContext, CheckReport, ResumeChecker, Status
from ..errors import ResumeAnalyzerError
from ..extractors import SkillExtractor
from ..matcher import ResumeMatcher
from ..models import Job, MatchResult, Resume
from ..parser import ResumeParser
from .components import (
    SAMPLE_RESUME,
    LoadedResume,
    View,
    pills,
    show_html,
)
from .kit import ApplicationKitSection, LinkedInSection, Target
from .landing import landing_sections

ICONS = {
    Status.PASS: "✅",
    Status.WARN: "⚠️",
    Status.FAIL: "❌",
    Status.INFO: "ℹ️",
}
RESUME_KEY = "resume"


class CheckerView(View):
    """Helps a candidate improve their own resume."""

    def __init__(self, charts: ChartFactory | None = None) -> None:
        self._parser = ResumeParser()
        self._matcher = ResumeMatcher()
        self._checker = ResumeChecker()
        self._skills = SkillExtractor()
        self._charts = charts or ChartFactory()
        self._kit = ApplicationKitSection()
        self._linkedin = LinkedInSection()

    def render(self) -> None:
        """Draw the form, then the review."""
        left, right = st.columns([3, 2])
        with left:
            source = self._file_form()
        with right:
            target = self._target_form()
        st.caption(
            "🔒 Everything runs on your own computer. Nothing is uploaded or"
            " shared."
        )
        if source is None:
            landing_sections()
            return
        name, data = source
        try:
            loaded = self._load(name, data)
        except ResumeAnalyzerError as error:
            st.error(str(error))
            return
        st.session_state[RESUME_KEY] = loaded
        match = self._match(loaded.resume, target)
        report = self._checker.run(
            CheckContext(name, len(data), loaded.text, loaded.resume, match)
        )
        self._celebrate(name, report.overall)
        self._show_review(report, match)
        self._show_charts(report, match)
        self._show_fix_list(report)
        self._kit.render(loaded, match, target)
        self._linkedin.render(loaded.resume)

    @staticmethod
    def _file_form() -> tuple[str, bytes] | None:
        """Return the chosen file as (name, content)."""
        upload = st.file_uploader(
            "Drop your resume here - PDF, DOCX or TXT (max 2 MB)",
            type=["pdf", "docx", "txt"],
            key="check_upload",
        )
        sample = st.checkbox(
            "Preview with the built-in student resume",
            key="check_sample_preview",
        )
        if sample:
            return SAMPLE_RESUME.name, SAMPLE_RESUME.read_bytes()
        return (upload.name, upload.getvalue()) if upload else None

    @staticmethod
    def _target_form() -> Target:
        """Ask about the role the user wants."""
        role = st.text_input(
            "Target role (optional)", placeholder="e.g. Junior Data Analyst"
        )
        company = st.text_input(
            "Company (optional)", placeholder="Company name"
        )
        stage = st.selectbox(
            "Career stage", [stage.value for stage in CareerStage]
        )
        job_description = st.text_area(
            "Paste a job description (optional)",
            height=130,
            placeholder="Add the role requirements to find keyword gaps...",
        )
        return Target(
            role or "",
            company or "",
            CareerStage(stage),
            job_description or "",
        )

    def _load(self, name: str, data: bytes) -> LoadedResume:
        """Read and parse the chosen file."""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / Path(name).name
            path.write_bytes(data)
            text = self._parser.reader.read(path)
        return LoadedResume(text, self._parser.parse_text(text, name))

    def _match(self, resume: Resume, target: Target) -> MatchResult | None:
        """Compare with the skills named in the job description."""
        wanted = self._skills.extract(target.job_description)
        if not wanted:
            return None
        job = Job(title=target.role or "Target role", required_skills=wanted)
        return self._matcher.match(resume, job)

    @staticmethod
    def _celebrate(name: str, score: int) -> None:
        """Show balloons once for a very good resume."""
        if score >= 85 and st.session_state.get("party") != name:
            st.balloons()
            st.session_state["party"] = name

    @staticmethod
    def _verdict(score: int) -> str:
        """One-line summary of the score."""
        if score >= 80:
            return "Strong - mostly ready to send."
        if score >= 60:
            return "Good start - fix the items on the right."
        return "Needs work - start with the red items."

    @staticmethod
    def _ring(score: int) -> str:
        """Return the circular score display as HTML."""
        color = "#f43f5e"
        if score >= 60:
            color = "#10b981" if score >= 80 else "#f59e0b"
        return (
            f'<div class="aring" style="--p:{score};--c:{color}"><div'
            ' class="aring-in"><span class="count"'
            f' style="--t:{score}"></span><small>out of 100</small></div>'
            "</div>"
        )

    def _show_review(
        self, report: CheckReport, match: MatchResult | None
    ) -> None:
        """Draw the score on the left and every check on the right."""
        side, main = st.columns([1, 2])
        with side:
            show_html(self._ring(report.overall))
            st.markdown(f"#### Resume score\n{self._verdict(report.overall)}")
            for category, score in report.categories.items():
                st.caption(f"{category}: {'n/a' if score is None else score}")
                st.progress(score or 0)
            if match:
                show_html(
                    "**Job keywords**<br>"
                    + pills(match.matched_required, "ok")
                    + pills(match.missing_required, "miss")
                )
        with main:
            for category, score in report.categories.items():
                shown = "n/a" if score is None else score
                with st.expander(f"{category} - {shown}", expanded=True):
                    for check in report.checks:
                        if check.category != category:
                            continue
                        st.markdown(
                            f"{ICONS[check.status]} **{check.name}** -"
                            f" {check.detail}"
                        )
                        if check.tip and check.status is not Status.PASS:
                            st.caption(f"Fix: {check.tip}")

    def _show_charts(
        self, report: CheckReport, match: MatchResult | None
    ) -> None:
        """Draw the score map next to the keywords or check results."""
        left, right = st.columns(2)
        left.plotly_chart(
            self._charts.radar(report.categories), width="stretch"
        )
        donut = (
            self._charts.keyword_donut(match)
            if match
            else self._charts.status_donut(report.checks)
        )
        right.plotly_chart(donut, width="stretch")

    @staticmethod
    def _show_fix_list(report: CheckReport) -> None:
        """Draw the tips as a list that can be ticked off."""
        st.subheader("Your fix list")
        if not report.to_fix:
            st.success("Nothing to fix - great resume!")
        for number, check in enumerate(report.to_fix):
            st.checkbox(f"{check.name}: {check.tip}", key=f"todo_{number}")
        st.download_button(
            "Download checklist (.txt)",
            report.to_text(),
            file_name="resume_checklist.txt",
        )
