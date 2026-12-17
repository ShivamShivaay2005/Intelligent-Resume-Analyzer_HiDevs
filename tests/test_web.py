"""Drives the real web app without a browser."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parent.parent / "app.py"


@pytest.fixture
def app() -> AppTest:
    test = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not test.exception
    return test


def click(app: AppTest, label: str) -> None:
    next(b for b in app.button if b.label == label).click()
    app.run()
    assert not app.exception


def tick(app: AppTest, label: str) -> None:
    next(c for c in app.checkbox if label in c.label).check()
    app.run()
    assert not app.exception


def page_text(app: AppTest) -> str:
    return "\n".join(item.value for item in app.markdown)


def test_recruiter_mode_ranks_the_samples(app: AppTest) -> None:
    tick(app, "3 sample resumes")
    click(app, "Analyze candidates")
    text = page_text(app)
    positions = [text.index(n) for n in ("Priya", "Rahul", "Amit Kumar")]
    assert positions == sorted(positions)


def test_recruiter_mode_asks_for_files_and_skills(app: AppTest) -> None:
    click(app, "Analyze candidates")
    assert any("upload at least one" in info.value for info in app.info)
    skills = next(a for a in app.text_area if "Required" in a.label)
    skills.set_value("")
    click(app, "Analyze candidates")
    assert any("required skill" in error.value for error in app.error)


def test_resume_checker_with_a_job_description(app: AppTest) -> None:
    job = next(a for a in app.text_area if "Paste a job" in a.label)
    job.set_value("Python, SQL and Kubernetes")
    tick(app, "built-in student resume")
    assert "Resume score" in page_text(app)
    assert app.metric[0].value == "67%"


def test_edited_summary_reaches_the_resume_draft(app: AppTest) -> None:
    tick(app, "built-in student resume")
    boxes = {area.label: area for area in app.text_area}
    boxes["Editable resume summary starter"].set_value("My new summary")
    app.run()
    boxes = {area.label: area for area in app.text_area}
    draft = boxes["Editable ATS-friendly resume draft"].value
    assert "My new summary" in str(draft)


def test_skill_guide_opens_and_closes(app: AppTest) -> None:
    click(app, "★ Skill level guide")
    assert "Skill mentions in the resume" in page_text(app)
    click(app, "★ Skill level guide")
    assert "Skill mentions in the resume" not in page_text(app)


def test_assistant_needs_candidates(app: AppTest) -> None:
    assert any("Open Recruiter mode" in info.value for info in app.info)


@pytest.mark.usefixtures("fake_embeddings")
def test_assistant_finds_evidence(app: AppTest) -> None:
    tick(app, "3 sample resumes")
    click(app, "Analyze candidates")
    click(app, "Start AI search")
    assert any("Related experience" in s.value for s in app.subheader)
    box = next(t for t in app.text_input if t.label == "Your question")
    box.set_value("Who knows SQL?")
    click(app, "Ask")
    assert any(text.value.startswith("[1] ") for text in app.text)
    write = next(c for c in app.checkbox if "Groq" in c.label)
    assert write.disabled


def test_game_works_without_st_iframe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delattr("streamlit.iframe", raising=False)
    test = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not test.exception
    assert "SKILL LOADOUT" in page_text(test)
