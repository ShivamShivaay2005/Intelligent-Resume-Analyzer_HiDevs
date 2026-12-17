import io
import zipfile
from dataclasses import replace

import pypdf

from resume_analyzer.application_kit import (
    ApplicationKit,
    ApplicationKitBuilder,
    CareerStage,
)
from resume_analyzer.charts import ChartFactory
from resume_analyzer.exporters import DocxExporter, PdfExporter, TextExporter
from resume_analyzer.game import SkillQuest
from resume_analyzer.linkedin import LinkedInAdvisor
from resume_analyzer.matcher import ResumeMatcher
from resume_analyzer.models import Job, Resume


def build_kit(text: str, resume: Resume, job: Job) -> ApplicationKit:
    match = ResumeMatcher().match(resume, job)
    return ApplicationKitBuilder().build(
        resume, text, "Developer", "Acme", CareerStage.EXPERIENCED, match
    )


def test_kit_uses_only_resume_facts(
    priya_text: str, priya: Resume, job: Job
) -> None:
    kit = build_kit(priya_text, priya, job)
    assert kit.name == "Priya Sharma"
    assert "DataNest" in kit.resume_draft
    assert "Acme" in kit.letter
    assert kit.coverage == 100
    draft = kit.resume_draft
    assert draft.index("SUMMARY") < draft.index("DataNest")


def test_kit_for_a_student_without_details() -> None:
    kit = ApplicationKitBuilder().build(Resume(file="a.txt"), "")
    assert kit.coverage is None
    assert "[Your name]" in kit.letter
    assert "Education → Projects" in kit.section_order


def test_exports_contain_the_edits(
    priya_text: str, priya: Resume, job: Job
) -> None:
    kit = replace(build_kit(priya_text, priya, job), letter="My own letter")
    assert b"My own letter" in TextExporter().export(kit)
    with zipfile.ZipFile(io.BytesIO(DocxExporter().export(kit))) as archive:
        assert b"My own letter" in archive.read("word/document.xml")
    pages = pypdf.PdfReader(io.BytesIO(PdfExporter().export(kit))).pages
    assert "My own letter" in "".join(p.extract_text() for p in pages)


def test_linkedin_suggestions(priya: Resume) -> None:
    tips = LinkedInAdvisor().suggest(priya)
    assert len(tips.headlines) == 3
    assert len(tips.skills) == 5
    assert all(tag.startswith("#") for tag in tips.hashtags)


def test_game_levels_and_safe_html() -> None:
    quest = SkillQuest()
    levels = quest.levels("SQL once. Python python PYTHON.", ["sql", "python"])
    assert [(item.skill, item.level) for item in levels] == [
        ("python", "Proficient"),
        ("sql", "Novice"),
    ]
    html = quest.build_html("Priya <b>", levels, "</script>@x.com")
    assert "Python" in html
    assert "<b>" not in html
    assert "</script>@x.com" not in html


def test_candidate_chart_stacks_every_part(priya: Resume, job: Job) -> None:
    result = ResumeMatcher().match(priya, job)
    figure = ChartFactory().candidate_bars([result])
    assert len(figure.data) == 4
    assert sum(bar.y[0] for bar in figure.data) == result.score
