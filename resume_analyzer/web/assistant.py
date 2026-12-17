"""AI assistant: search by meaning across the screened candidates."""

from __future__ import annotations

from collections.abc import Sequence

import streamlit as st

from ..ai.assistant import Answer, RecruiterAssistant
from ..ai.index import ResumeIndex
from ..ai.llm import KEY_VARIABLE, GroqModel
from ..ai.semantic import SemanticMatcher
from ..ai.vector_store import Evidence
from ..errors import AiUnavailableError
from ..service import ScreeningOutcome
from ..skills_db import display_name
from .components import View
from .recruiter import STATE_KEY

INDEX_KEY = "ai_index"
ANSWER_KEY = "ai_answer"


class AssistantView(View):
    """Shows related experience and answers questions with evidence."""

    def render(self) -> None:
        """Draw the assistant for the candidates from Recruiter mode."""
        outcome: ScreeningOutcome | None = st.session_state.get(STATE_KEY)
        if outcome is None or not outcome.candidates:
            st.info(
                "Open Recruiter mode and analyze some candidates first. The"
                " assistant works with those resumes."
            )
            return
        st.caption(
            "Search runs on this computer. The first use downloads a model of"
            " about 80 MB. AI results never change the match score."
        )
        index = self._index(outcome)
        if index is None:
            if not st.button("Start AI search", type="primary"):
                return
            try:
                with st.spinner("Reading the resumes by meaning..."):
                    index = ResumeIndex()
                    index.add(outcome.candidates)
            except AiUnavailableError as error:
                st.error(str(error))
                return
            st.session_state[INDEX_KEY] = (outcome, index)
            st.session_state.pop(ANSWER_KEY, None)
        self._question_form(outcome, index)
        self._related_skills(outcome, index)

    @staticmethod
    def _index(outcome: ScreeningOutcome) -> ResumeIndex | None:
        """Return the index if it was built for these candidates."""
        saved = st.session_state.get(INDEX_KEY)
        if saved is None or saved[0] is not outcome:
            return None
        index: ResumeIndex = saved[1]
        return index

    def _question_form(
        self, outcome: ScreeningOutcome, index: ResumeIndex
    ) -> None:
        """Ask a question and show the latest answer."""
        st.subheader("Ask about the candidates")
        model = GroqModel.from_environment()
        with st.form("ai_question"):
            question = st.text_input(
                "Your question",
                placeholder="Who has put machine learning models into use?",
                max_chars=500,
            )
            write = st.checkbox(
                "Write an answer with Groq",
                disabled=model is None,
                help=(
                    "Sends your question and the passages found to Groq."
                    " Names, emails, phone numbers and links are removed"
                    " first."
                ),
            )
            asked = st.form_submit_button("Ask", type="primary")
        if model is None:
            st.caption(
                f"To get written answers, set {KEY_VARIABLE} and restart the"
                " app. Without it, you still see the matching passages."
            )
        if asked and question:
            assistant = RecruiterAssistant(
                index,
                [item.result.candidate for item in outcome.candidates],
                model if write else None,
            )
            st.session_state.pop(ANSWER_KEY, None)
            try:
                with st.spinner("Searching the resumes..."):
                    st.session_state[ANSWER_KEY] = assistant.ask(question)
            except AiUnavailableError as error:
                st.error(str(error))
        answer: Answer | None = st.session_state.get(ANSWER_KEY)
        if answer is not None:
            self._show_answer(answer)

    def _show_answer(self, answer: Answer) -> None:
        """Show the written answer, then the passages behind it."""
        if answer.text:
            st.text(answer.text)
            st.caption("Written by AI. Check it against the passages below.")
        self._show_evidence(answer.evidence)

    @staticmethod
    def _show_evidence(evidence: Sequence[Evidence]) -> None:
        """List passages as plain text, so resumes cannot add markup."""
        for number, item in enumerate(evidence, 1):
            with st.container(border=True):
                st.text(
                    f"[{number}] {item.passage.candidate} ·"
                    f" {item.passage.section}"
                )
                st.text(item.passage.text)
                st.caption(f"Similarity {item.similarity:.2f}")

    @staticmethod
    def _related_skills(outcome: ScreeningOutcome, index: ResumeIndex) -> None:
        """Show possible evidence for skills marked as missing."""
        st.subheader("Related experience for missing skills")
        st.caption(
            "These skills were not found by name, but a passage is close in"
            " meaning. Ask the candidate about them."
        )
        matcher = SemanticMatcher(index)
        shown = False
        for candidate in outcome.ranked:
            related = matcher.related(candidate)
            if not related:
                continue
            shown = True
            with st.expander(candidate.result.candidate, expanded=True):
                for item in related:
                    st.markdown(f"**{display_name(item.skill)}**")
                    st.text(item.evidence.passage.text)
                    st.caption(f"Similarity {item.evidence.similarity:.2f}")
        if not shown:
            st.write("No related experience was found.")
