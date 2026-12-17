"""Recruiter mode: job form, uploads, ranking and downloads."""

from __future__ import annotations

import json
from html import escape

import streamlit as st

from ..charts import ChartFactory
from ..errors import ResumeAnalyzerError
from ..models import EducationLevel, Job, MatchResult, Recommendation
from ..report import PART_LABELS
from ..service import ScreenedCandidate, ScreeningOutcome, ScreeningService
from .components import SAMPLES, View, pills, show_html, split_list

COLORS = {
    Recommendation.STRONG: "#10b981",
    Recommendation.RECOMMENDED: "#38bdf8",
    Recommendation.CONSIDER: "#f59e0b",
    Recommendation.NOT_RECOMMENDED: "#f43f5e",
}
STATE_KEY = "outcome"


class RecruiterView(View):
    """Lets a recruiter compare several candidates for one job."""

    def __init__(
        self,
        service: ScreeningService | None = None,
        charts: ChartFactory | None = None,
    ) -> None:
        self._service = service or ScreeningService()
        self._charts = charts or ChartFactory()

    def render(self) -> None:
        """Draw the form, then the latest results."""
        job_data = self._job_form()
        files = self._file_form()
        if st.button("Analyze candidates", type="primary", width="stretch"):
            try:
                job = Job.from_dict(job_data)
            except ResumeAnalyzerError as error:
                st.error(str(error))
                return
            if not files:
                st.info(
                    "Please upload at least one resume or tick the sample"
                    " option."
                )
                return
            with st.spinner("Reading resumes and scoring candidates..."):
                st.session_state[STATE_KEY] = self._service.screen_uploads(
                    files, job
                )
        outcome = st.session_state.get(STATE_KEY)
        if outcome is not None:
            self._show_outcome(outcome)

    @staticmethod
    def _job_form() -> dict[str, object]:
        """Ask for the job requirements."""
        with st.expander("Job requirements", expanded=True):
            title = st.text_input("Job title", "Python Developer (AI)")
            required = st.text_area(
                "Required skills (comma separated)",
                "python, sql, git, rest api, machine learning",
            )
            preferred = st.text_area(
                "Preferred skills", "docker, langchain, aws, fastapi"
            )
            years = st.number_input(
                "Minimum experience (years)", 0.0, 30.0, 3.0, 0.5
            )
            education = st.selectbox(
                "Minimum education",
                EducationLevel.labels(),
                index=EducationLevel.BACHELOR.value,
            )
        return {
            "title": title,
            "required_skills": split_list(required or ""),
            "preferred_skills": split_list(preferred or ""),
            "min_experience_years": years,
            "education": education,
        }

    @staticmethod
    def _file_form() -> list[tuple[str, bytes]]:
        """Ask for resumes and return (file name, content) pairs."""
        uploads = st.file_uploader(
            "Upload resumes (PDF, DOCX, TXT)",
            type=["pdf", "docx", "txt", "md"],
            accept_multiple_files=True,
        )
        files = [(upload.name, upload.getvalue()) for upload in uploads]
        if st.checkbox("Or try with the 3 sample resumes"):
            files += [
                (path.name, path.read_bytes())
                for path in sorted(SAMPLES.glob("*.txt"))
            ]
        return files

    def _show_outcome(self, outcome: ScreeningOutcome) -> None:
        """Draw the statistics, ranking, chart and downloads."""
        for failure in outcome.failures:
            st.error(f"{failure.file}: {failure.error}")
        ranked = outcome.ranked
        if not ranked:
            return
        self._show_stats([item.result.score for item in ranked])
        st.subheader("Leaderboard")
        for rank, item in enumerate(ranked, 1):
            self._show_card(rank, item)
        st.plotly_chart(
            self._charts.candidate_bars([item.result for item in ranked]),
            width="stretch",
        )
        left, right = st.columns(2)
        left.download_button(
            "Download results (.json)",
            json.dumps(outcome.to_dict(), indent=2, ensure_ascii=False),
            file_name="results.json",
            width="stretch",
        )
        right.download_button(
            "Download shortlist summary (.txt)",
            outcome.summary,
            file_name="summary.txt",
            width="stretch",
        )

    @staticmethod
    def _show_stats(scores: list[float]) -> None:
        """Draw the four headline numbers."""
        stats = [
            (len(scores), "Candidates"),
            (max(scores), "Top score"),
            (round(sum(scores) / len(scores), 1), "Average score"),
            (sum(score >= 65 for score in scores), "Shortlisted (65+)"),
        ]
        for column, (value, label) in zip(st.columns(4), stats, strict=True):
            column.markdown(
                f'<div class="stat"><b>{value}</b><small>{label}</small>'
                "</div>",
                unsafe_allow_html=True,
            )

    def _show_card(self, rank: int, item: ScreenedCandidate) -> None:
        """Draw one ranked candidate with the full analysis below."""
        result = item.result
        color = COLORS[result.recommendation]
        ring = f"conic-gradient({color} {result.score}%, #e5e7eb 0)"
        show_html(
            f'<div class="card"><div class="rank">#{rank}</div>'
            f'<div class="ring" style="background:{ring}">'
            f"<span>{result.score:.0f}</span></div>"
            '<div><div style="font-size:1.15rem;font-weight:600">'
            f'{escape(result.candidate)}</div><div class="meta">'
            f"{escape(result.email or 'No email found')} &nbsp;|&nbsp; "
            f"{result.candidate_experience_years} yrs exp</div>"
            f'<span class="badge" style="background:{color}26;color:{color}">'
            f"{result.recommendation.value}</span></div></div>"
        )
        with st.expander("View full analysis"):
            self._show_breakdown(result)
            for warning in item.resume.warnings:
                st.warning(warning)
            file_name = f"{rank}_{result.candidate}_report.txt"
            st.download_button(
                "Download report (.txt)",
                item.report,
                file_name=file_name.replace(" ", "_"),
                key=f"dl_{rank}",
            )

    @staticmethod
    def _show_breakdown(result: MatchResult) -> None:
        """Draw the points and the matched and missing skills."""
        for key, part in result.breakdown.items():
            st.caption(
                f"{PART_LABELS[key]}: {part.percent}% match"
                f" ({part.points}/{part.weight:g} pts)"
            )
            st.progress(min(int(part.percent), 100))
        show_html(
            "**Required skills**<br>"
            + pills(result.matched_required, "ok")
            + pills(result.missing_required, "miss")
        )
        show_html(
            "**Preferred skills**<br>"
            + pills(result.matched_preferred, "ok")
            + pills(result.missing_preferred, "miss")
        )
