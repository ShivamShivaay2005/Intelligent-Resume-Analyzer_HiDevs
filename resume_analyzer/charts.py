"""Interactive charts (Plotly) used by the web interface."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import plotly.graph_objects as go

from .checks import Check, Status
from .models import MatchResult
from .report import PART_LABELS

TEAL, GREEN, AMBER, RED = "#0d9488", "#10b981", "#f59e0b", "#f43f5e"
PART_COLORS = {
    "required_skills": TEAL,
    "preferred_skills": "#38bdf8",
    "experience": AMBER,
    "education": "#a78bfa",
}


class ChartFactory:
    """Builds charts that share one look."""

    def __init__(self, text_color: str = "#161a2b") -> None:
        self._text_color = text_color

    def _style(self, figure: go.Figure, **layout: Any) -> go.Figure:
        """Apply the shared colours and margins."""
        figure.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            font={"color": self._text_color},
            margin={"l": 20, "r": 20, "t": 30, "b": 20},
            **layout,
        )
        return figure

    def radar(self, categories: Mapping[str, int | None]) -> go.Figure:
        """Radar chart of the category scores."""
        scored = {k: v for k, v in categories.items() if v is not None}
        names, values = list(scored), list(scored.values())
        figure = go.Figure(
            go.Scatterpolar(
                r=values + values[:1],
                theta=names + names[:1],
                fill="toself",
                line_color=TEAL,
                hovertemplate="%{theta}: %{r}<extra></extra>",
            )
        )
        return self._style(
            figure,
            polar={"radialaxis": {"range": [0, 100]}},
            showlegend=False,
            height=320,
            title="Score map",
        )

    def _donut(
        self,
        labels: Sequence[str],
        values: Sequence[int],
        colors: Sequence[str],
        title: str,
    ) -> go.Figure:
        """Donut chart of counts."""
        figure = go.Figure(
            go.Pie(
                labels=labels,
                values=values,
                hole=0.6,
                marker={"colors": colors},
                textinfo="label+value",
            )
        )
        return self._style(figure, height=320, showlegend=False, title=title)

    def status_donut(self, checks: Sequence[Check]) -> go.Figure:
        """Donut of passed, warning and failed checks."""
        statuses = (Status.PASS, Status.WARN, Status.FAIL)
        return self._donut(
            ["Passed", "Warnings", "Failed"],
            [sum(c.status is status for c in checks) for status in statuses],
            [GREEN, AMBER, RED],
            "Check results",
        )

    def keyword_donut(self, match: MatchResult) -> go.Figure:
        """Donut of matched and missing job skills."""
        return self._donut(
            ["Matched", "Missing"],
            [len(match.matched_required), len(match.missing_required)],
            [GREEN, RED],
            "Job keywords",
        )

    def candidate_bars(self, results: Sequence[MatchResult]) -> go.Figure:
        """Stacked bars showing where each candidate's points come from."""
        figure = go.Figure()
        for key, color in PART_COLORS.items():
            figure.add_bar(
                name=PART_LABELS[key],
                x=[result.candidate for result in results],
                y=[result.breakdown[key].points for result in results],
                marker_color=color,
            )
        return self._style(
            figure,
            barmode="stack",
            height=340,
            title="Where each candidate's points come from",
            yaxis={"title": "Points (out of 100)", "range": [0, 100]},
        )
