from dataclasses import replace

import pytest

from resume_analyzer.errors import JobFormatError
from resume_analyzer.matcher import ExperienceRule, ResumeMatcher
from resume_analyzer.models import (
    EducationLevel,
    Job,
    Recommendation,
    Resume,
)

PERFECT = Resume(
    file="a.txt",
    name="Asha",
    skills=("python", "sql", "git", "docker"),
    experience_years=3,
    education=EducationLevel.BACHELOR,
)


def test_perfect_candidate(job: Job) -> None:
    result = ResumeMatcher().match(PERFECT, job)
    assert result.score == 100
    assert result.recommendation is Recommendation.STRONG
    assert result.missing == ()


def test_empty_candidate(job: Job) -> None:
    result = ResumeMatcher().match(Resume(file="b.txt"), job)
    assert result.score == 0
    assert result.candidate == "b.txt"
    assert result.recommendation is Recommendation.NOT_RECOMMENDED


def test_points_are_added_up(job: Job) -> None:
    resume = replace(
        PERFECT,
        skills=("python",),
        experience_years=1,
        education=EducationLevel.DIPLOMA,
    )
    result = ResumeMatcher().match(resume, job)
    points = {key: part.points for key, part in result.breakdown.items()}
    assert points == {
        "required_skills": 18.3,
        "preferred_skills": 0.0,
        "experience": 10.0,
        "education": 5.0,
    }
    assert result.score == 33.3


def test_custom_weights_keep_the_score_in_range(
    job_data: dict[str, object],
) -> None:
    job = Job.from_dict(job_data | {"weights": {"required_skills": 200}})
    assert ResumeMatcher().match(PERFECT, job).score == 100


def test_custom_rules_can_be_used(job: Job) -> None:
    matcher = ResumeMatcher(rules=[ExperienceRule()])
    result = matcher.match(replace(PERFECT, experience_years=1), job)
    assert result.score == 50


def test_job_without_optional_parts() -> None:
    job = Job.from_dict({"title": "Any", "required_skills": ["SQL", "sql"]})
    assert job.required_skills == ("sql",)
    resume = Resume(file="a.txt", skills=("sql",))
    assert ResumeMatcher().match(resume, job).score == 100


@pytest.mark.parametrize(
    ("score", "coverage", "expected"),
    [
        (80, 70, Recommendation.STRONG),
        (90, 50, Recommendation.RECOMMENDED),
        (65, 100, Recommendation.RECOMMENDED),
        (50, 100, Recommendation.CONSIDER),
        (49.9, 100, Recommendation.NOT_RECOMMENDED),
    ],
)
def test_recommendation_limits(
    score: float, coverage: float, expected: Recommendation
) -> None:
    assert Recommendation.from_score(score, coverage) is expected


@pytest.mark.parametrize(
    "change",
    [
        {"title": None},
        {"required_skills": None},
        {"required_skills": "python"},
        {"required_skills": ["", " "]},
        {"required_skills": [None]},
        {"min_experience_years": -1},
        {"min_experience_years": "many"},
        {"min_experience_years": float("nan")},
        {"education": "wizard"},
        {"weights": "abc"},
        {"weights": {"hobby": 5}},
        {"weights": {"experience": -50}},
        {"weights": {"experience": "high"}},
        {
            "weights": {
                "required_skills": 0,
                "preferred_skills": 0,
                "experience": 0,
                "education": 0,
            }
        },
    ],
)
def test_bad_jobs_are_rejected(
    job_data: dict[str, object], change: dict[str, object]
) -> None:
    with pytest.raises(JobFormatError):
        Job.from_dict(job_data | change)


def test_job_must_be_an_object() -> None:
    with pytest.raises(JobFormatError):
        Job.from_dict(["python"])
