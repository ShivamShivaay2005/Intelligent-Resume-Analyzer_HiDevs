"""Shared test data."""

from pathlib import Path

import pytest

from resume_analyzer.models import Job, Resume
from resume_analyzer.parser import ResumeParser

SAMPLE_DATA = Path(__file__).resolve().parent.parent / "sample_data"


@pytest.fixture
def samples() -> Path:
    return SAMPLE_DATA / "resumes"


@pytest.fixture
def job_file() -> Path:
    return SAMPLE_DATA / "job.json"


@pytest.fixture
def job_data() -> dict[str, object]:
    return {
        "title": "Python Developer",
        "required_skills": ["python", "sql", "git"],
        "preferred_skills": ["docker"],
        "min_experience_years": 2,
        "education": "bachelor",
    }


@pytest.fixture
def job(job_data: dict[str, object]) -> Job:
    return Job.from_dict(job_data)


@pytest.fixture
def priya_text(samples: Path) -> str:
    return (samples / "priya_sharma.txt").read_text(encoding="utf-8")


@pytest.fixture
def priya(priya_text: str) -> Resume:
    return ResumeParser().parse_text(priya_text, "priya_sharma.txt")
