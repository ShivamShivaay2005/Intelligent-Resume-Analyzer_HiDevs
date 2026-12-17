"""Interactive charts (Plotly) used by the web interface."""

import plotly.graph_objects as go

TEAL, GREEN, AMBER, RED = "#0d9488", "#10b981", "#f59e0b", "#f43f5e"
BASE = {
    "paper_bgcolor": "rgba(0,0,0,0)",
    "font": {"color": "#0f172a"},
    "margin": {"l": 20, "r": 20, "t": 30, "b": 20},
}
PARTS = {
    "required_skills": ("Required skills", TEAL),
    "preferred_skills": ("Preferred skills", "#38bdf8"),
    "experience": ("Experience", AMBER),
    "education": ("Education", "#a78bfa"),
}


def gauge(score):
    """Dial chart for one score."""
    color = GREEN if score >= 80 else AMBER if score >= 60 else RED
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=score,
            number={"suffix": "/100"},
            gauge={
                "axis": {"range": [0, 100]},
                "bar": {"color": color},
                "steps": [
                    {"range": [0, 60], "color": "#fee2e2"},
                    {"range": [60, 80], "color": "#fef3c7"},
                    {"range": [80, 100], "color": "#dcfce7"},
                ],
            },
        )
    )
    fig.update_layout(height=230, **BASE)
    return fig


def radar(tiers):
    """Radar chart of the category scores."""
    cats = [c for c, v in tiers.items() if v is not None]
    vals = [tiers[c] for c in cats]
    fig = go.Figure(
        go.Scatterpolar(
            r=vals + vals[:1],
            theta=cats + cats[:1],
            fill="toself",
            line_color=TEAL,
            hovertemplate="%{theta}: %{r}<extra></extra>",
        )
    )
    fig.update_layout(
        polar={"radialaxis": {"range": [0, 100]}},
        showlegend=False,
        height=320,
        title="Score map",
        **BASE
    )
    return fig


def donut(labels, values, colors, title):
    """Donut chart of counts."""
    fig = go.Figure(
        go.Pie(
            labels=labels,
            values=values,
            hole=0.6,
            marker={"colors": colors},
            textinfo="label+value",
        )
    )
    fig.update_layout(height=320, showlegend=False, title=title, **BASE)
    return fig


def status_donut(checks):
    """Donut of passed, warning and failed checks."""
    names = ["pass", "warn", "fail"]
    counts = [sum(c["status"] == n for c in checks) for n in names]
    return donut(
        ["Passed", "Warnings", "Failed"],
        counts,
        [GREEN, AMBER, RED],
        "Check results",
    )


def keyword_donut(matched, missing):
    """Donut of matched and missing job skills."""
    return donut(
        ["Matched", "Missing"],
        [len(matched), len(missing)],
        [GREEN, RED],
        "Job keywords",
    )


def candidate_bars(results):
    """Bar chart comparing candidate scores."""
    names = [str(r["candidate"]) for r in results]
    fig = go.Figure()
    for key, (label, color) in PARTS.items():
        fig.add_bar(
            name=label,
            x=names,
            y=[r["breakdown"][key]["points"] for r in results],
            marker_color=color,
        )
    fig.update_layout(
        barmode="stack",
        height=340,
        title="Where each candidate's points come from",
        yaxis={"title": "Points (out of 100)", "range": [0, 100]},
        **BASE
    )
    return fig
