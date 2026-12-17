from pathlib import Path

from resume_analyzer.models import EducationLevel, Resume
from resume_analyzer.parser import ResumeParser


def test_sample_resume(samples: Path) -> None:
    resume = ResumeParser().parse_file(samples / "priya_sharma.txt")
    assert resume.name == "Priya Sharma"
    assert resume.email == "priya.sharma@example.com"
    assert resume.phone
    assert resume.education is EducationLevel.BACHELOR
    assert "python" in resume.skills
    assert resume.experience_years >= 5
    assert resume.warnings == ()


def test_missing_details_become_warnings() -> None:
    resume = ResumeParser().parse_text("hello world")
    assert resume.name is None
    assert len(resume.warnings) == 5


def test_guessed_name_is_flagged() -> None:
    resume = ResumeParser().parse_text("Contact: john.doe@x.com")
    assert resume.name == "John Doe"
    assert any("guessed" in warning for warning in resume.warnings)


def test_resume_can_be_saved_as_json(priya: Resume) -> None:
    assert priya.to_dict()["education"] == "bachelor"
