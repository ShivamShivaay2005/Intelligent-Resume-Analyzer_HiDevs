"""Matching: compare a resume with a job and give a 0-100 score."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import ClassVar

from .models import (
    EducationLevel,
    Job,
    MatchResult,
    Recommendation,
    Resume,
    ScorePart,
)
from .skills_db import normalize_skill


class ScoringRule(ABC):
    """One part of the score. Subclasses decide how it is measured."""

    key: ClassVar[str]  # also the name of its weight in ScoringWeights

    @abstractmethod
    def percent(self, resume: Resume, job: Job) -> float:
        """Return how well the resume meets this part, from 0 to 100."""

    @staticmethod
    def coverage(resume: Resume, wanted: Sequence[str]) -> float:
        """Percentage of the wanted skills that the resume has."""
        if not wanted:
            return 100.0
        matched, _ = split_skills(resume, wanted)
        return 100.0 * len(matched) / len(wanted)


class RequiredSkillsRule(ScoringRule):
    """Share of the required skills the candidate has."""

    key = "required_skills"

    def percent(self, resume: Resume, job: Job) -> float:
        """Return the required skills covered, as a percentage."""
        return self.coverage(resume, job.required_skills)


class PreferredSkillsRule(ScoringRule):
    """Share of the preferred skills the candidate has."""

    key = "preferred_skills"

    def percent(self, resume: Resume, job: Job) -> float:
        """Return the preferred skills covered, as a percentage."""
        return self.coverage(resume, job.preferred_skills)


class ExperienceRule(ScoringRule):
    """Candidate's years compared with the years needed."""

    key = "experience"

    def percent(self, resume: Resume, job: Job) -> float:
        """Return the needed experience covered, at most 100."""
        if job.min_experience_years <= 0:
            return 100.0
        share = resume.experience_years / job.min_experience_years
        return min(share, 1.0) * 100


class EducationRule(ScoringRule):
    """Candidate's education compared with the level needed."""

    key = "education"

    def percent(self, resume: Resume, job: Job) -> float:
        """Return the needed education covered, at most 100."""
        if job.education is EducationLevel.NONE:
            return 100.0
        return min(100.0 * resume.education / job.education, 100.0)


def split_skills(
    resume: Resume, wanted: Sequence[str]
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Return (matched, missing) for a list of wanted skills."""
    have = {normalize_skill(skill) for skill in resume.skills}
    return (
        tuple(skill for skill in wanted if skill in have),
        tuple(skill for skill in wanted if skill not in have),
    )


class ResumeMatcher:
    """Applies every scoring rule and adds up the points."""

    def __init__(self, rules: Sequence[ScoringRule] | None = None) -> None:
        self._rules = rules or (
            RequiredSkillsRule(),
            PreferredSkillsRule(),
            ExperienceRule(),
            EducationRule(),
        )

    def match(self, resume: Resume, job: Job) -> MatchResult:
        """Score one resume against a job."""
        weights = {
            rule.key: float(getattr(job.weights, rule.key))
            for rule in self._rules
        }
        total = sum(weights.values())
        breakdown: dict[str, ScorePart] = {}
        score = 0.0
        for rule in self._rules:
            percent = rule.percent(resume, job)
            points = percent * weights[rule.key] / total
            score += points
            breakdown[rule.key] = ScorePart(
                percent=round(percent, 1),
                weight=weights[rule.key],
                points=round(points, 1),
            )
        score = round(score, 1)
        coverage = ScoringRule.coverage(resume, job.required_skills)
        matched_required, missing_required = split_skills(
            resume, job.required_skills
        )
        matched_preferred, missing_preferred = split_skills(
            resume, job.preferred_skills
        )
        return MatchResult(
            candidate=resume.name or resume.file or "Unknown",
            file=resume.file,
            email=resume.email,
            job_title=job.title,
            score=score,
            recommendation=Recommendation.from_score(score, coverage),
            breakdown=breakdown,
            matched_required=matched_required,
            missing_required=missing_required,
            matched_preferred=matched_preferred,
            missing_preferred=missing_preferred,
            candidate_experience_years=resume.experience_years,
            required_experience_years=job.min_experience_years,
            candidate_education=resume.education,
            required_education=job.education,
        )
