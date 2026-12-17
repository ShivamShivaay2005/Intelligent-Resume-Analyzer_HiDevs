"""Typed data models shared by every part of the application."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field, fields
from enum import Enum, IntEnum
from typing import Any, NamedTuple

from .errors import JobFormatError
from .skills_db import normalize_skill

JsonObject = dict[str, Any]


class EducationLevel(IntEnum):
    """Highest education, ordered so that levels can be compared."""

    NONE = 0
    DIPLOMA = 1
    BACHELOR = 2
    MASTER = 3
    PHD = 4

    @property
    def label(self) -> str:
        """The lower-case name used in job files and reports."""
        return self.name.lower()

    @classmethod
    def labels(cls) -> list[str]:
        """Every accepted name, lowest level first."""
        return [level.label for level in cls]

    @classmethod
    def from_label(cls, label: str) -> EducationLevel:
        """Turn a name such as "bachelor" into a level."""
        try:
            return cls[label.strip().upper()]
        except KeyError as exc:
            raise JobFormatError(
                f"'education' must be one of: {', '.join(cls.labels())}."
            ) from exc


class Recommendation(str, Enum):
    """Hiring recommendation given to a candidate."""

    STRONG = "Strongly Recommended"
    RECOMMENDED = "Recommended"
    CONSIDER = "Consider (Maybe)"
    NOT_RECOMMENDED = "Not Recommended"

    @classmethod
    def from_score(
        cls, score: float, required_coverage: float
    ) -> Recommendation:
        """Choose a recommendation from the score and required skills."""
        if score >= 80 and required_coverage >= 70:
            return cls.STRONG
        if score >= 65:
            return cls.RECOMMENDED
        if score >= 50:
            return cls.CONSIDER
        return cls.NOT_RECOMMENDED


def _clean_number(value: Any, label: str) -> float:
    """Return value as a float, rejecting text, negatives and infinity."""
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise JobFormatError(f"{label} must be a number.") from exc
    if not math.isfinite(number):
        raise JobFormatError(f"{label} must be a normal number.")
    if number < 0:
        raise JobFormatError(f"{label} cannot be negative.")
    return number


def _clean_skills(skills: Any, label: str) -> tuple[str, ...]:
    """Return sorted official skill names without blanks or duplicates."""
    if not isinstance(skills, list):
        raise JobFormatError(f"'{label}' must be a list.")
    if not all(isinstance(skill, str) for skill in skills):
        raise JobFormatError(f"Every item in '{label}' must be text.")
    return tuple(sorted({normalize_skill(s) for s in skills} - {""}))


@dataclass(frozen=True)
class ScoringWeights:
    """How much each part of the score is worth."""

    required_skills: float = 55
    preferred_skills: float = 15
    experience: float = 20
    education: float = 10

    @property
    def total(self) -> float:
        """Sum of all the weights."""
        return float(sum(asdict(self).values()))

    @classmethod
    def from_dict(cls, custom: Any) -> ScoringWeights:
        """Merge custom weights with the defaults after checking them."""
        if custom is None:
            return cls()
        if not isinstance(custom, Mapping):
            raise JobFormatError("'weights' must be an object of numbers.")
        names = [item.name for item in fields(cls)]
        unknown = sorted(str(key) for key in custom if key not in names)
        if unknown:
            raise JobFormatError(
                f"Unknown weights: {', '.join(unknown)}. "
                f"Use: {', '.join(names)}."
            )
        weights = cls(
            **{
                key: _clean_number(value, f"The '{key}' weight")
                for key, value in custom.items()
            }
        )
        if weights.total <= 0:
            raise JobFormatError("The weights must add up to more than zero.")
        return weights


@dataclass(frozen=True)
class Job:
    """A validated job description."""

    title: str
    required_skills: tuple[str, ...]
    preferred_skills: tuple[str, ...] = ()
    min_experience_years: float = 0.0
    education: EducationLevel = EducationLevel.NONE
    weights: ScoringWeights = field(default_factory=ScoringWeights)

    @property
    def skills(self) -> tuple[str, ...]:
        """All skills the job asks for, required and preferred."""
        return self.required_skills + self.preferred_skills

    @classmethod
    def from_dict(cls, data: Any) -> Job:
        """Check raw job data (for example from JSON) and build a Job."""
        if not isinstance(data, Mapping):
            raise JobFormatError("The job description must be a JSON object.")
        title = str(data.get("title") or "").strip()
        if not title:
            raise JobFormatError("The job needs a 'title'.")
        required = _clean_skills(
            data.get("required_skills"), "required_skills"
        )
        if not required:
            raise JobFormatError("The job needs at least one required skill.")
        return cls(
            title=title,
            required_skills=required,
            preferred_skills=_clean_skills(
                data.get("preferred_skills") or [], "preferred_skills"
            ),
            min_experience_years=_clean_number(
                data.get("min_experience_years") or 0,
                "'min_experience_years'",
            ),
            education=EducationLevel.from_label(
                str(data.get("education") or "none")
            ),
            weights=ScoringWeights.from_dict(data.get("weights")),
        )


@dataclass(frozen=True)
class Resume:
    """Details extracted from one resume."""

    file: str
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    skills: tuple[str, ...] = ()
    experience_years: float = 0.0
    education: EducationLevel = EducationLevel.NONE
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> JsonObject:
        """Return plain data that can be saved as JSON."""
        data = asdict(self)
        data["education"] = self.education.label
        return data


@dataclass(frozen=True)
class ScorePart:
    """One line of the score breakdown."""

    percent: float
    weight: float
    points: float


class ShortlistRow(NamedTuple):
    """The three values shown for a candidate in the shortlist."""

    candidate: str
    score: float
    recommendation: str


@dataclass(frozen=True)
class MatchResult:
    """How well one resume fits one job."""

    candidate: str
    file: str
    email: str | None
    job_title: str
    score: float
    recommendation: Recommendation
    breakdown: dict[str, ScorePart]
    matched_required: tuple[str, ...]
    missing_required: tuple[str, ...]
    matched_preferred: tuple[str, ...]
    missing_preferred: tuple[str, ...]
    candidate_experience_years: float
    required_experience_years: float
    candidate_education: EducationLevel
    required_education: EducationLevel

    @property
    def matched(self) -> tuple[str, ...]:
        """All job skills found in the resume."""
        return self.matched_required + self.matched_preferred

    @property
    def missing(self) -> tuple[str, ...]:
        """All job skills not found in the resume."""
        return self.missing_required + self.missing_preferred

    @property
    def row(self) -> ShortlistRow:
        """The values needed for the shortlist table."""
        return ShortlistRow(
            self.candidate, self.score, self.recommendation.value
        )

    def to_dict(self) -> JsonObject:
        """Return plain data that can be saved as JSON."""
        data = asdict(self)
        data["recommendation"] = self.recommendation.value
        data["candidate_education"] = self.candidate_education.label
        data["required_education"] = self.required_education.label
        return data
