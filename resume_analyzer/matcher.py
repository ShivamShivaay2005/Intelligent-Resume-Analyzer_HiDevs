"""Matching: compare a parsed resume with a job and give a 0-100 score."""

import math

from .errors import JobFormatError
from .parser import EDUCATION_LEVELS
from .skills_db import normalize_skill

# How much each part is worth (they add up to 100).
DEFAULT_WEIGHTS = {
    "required_skills": 55,
    "preferred_skills": 15,
    "experience": 20,
    "education": 10,
}


def _clean_number(value, label):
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


def _clean_skills(skills, label):
    """Return sorted official skill names without blanks or duplicates."""
    if not isinstance(skills, list):
        raise JobFormatError(f"'{label}' must be a list.")
    if not all(isinstance(skill, str) for skill in skills):
        raise JobFormatError(f"Every item in '{label}' must be text.")
    return sorted({normalize_skill(skill) for skill in skills} - {""})


def _clean_weights(custom):
    """Merge custom weights with the defaults after checking them."""
    weights = dict(DEFAULT_WEIGHTS)
    if custom is None:
        return weights
    if not isinstance(custom, dict):
        raise JobFormatError("'weights' must be an object of numbers.")
    unknown = sorted(set(custom) - set(DEFAULT_WEIGHTS))
    if unknown:
        raise JobFormatError(
            f"Unknown weights: {', '.join(unknown)}. "
            f"Use: {', '.join(DEFAULT_WEIGHTS)}."
        )
    for key, value in custom.items():
        weights[key] = _clean_number(value, f"The '{key}' weight")
    if sum(weights.values()) <= 0:
        raise JobFormatError("The weights must add up to more than zero.")
    return weights


def job_skills(job):
    """All skills a validated job asks for, required and preferred."""
    return job["required_skills"] + job["preferred_skills"]


def validate_job(job):
    """Check the job dictionary and return a clean, ready-to-use copy."""
    if not isinstance(job, dict):
        raise JobFormatError("The job description must be a JSON object.")

    title = str(job.get("title") or "").strip()
    if not title:
        raise JobFormatError("The job needs a 'title'.")

    required = _clean_skills(job.get("required_skills"), "required_skills")
    if not required:
        raise JobFormatError("The job needs at least one required skill.")
    preferred = _clean_skills(
        job.get("preferred_skills") or [], "preferred_skills"
    )
    min_years = _clean_number(
        job.get("min_experience_years") or 0, "'min_experience_years'"
    )

    education = str(job.get("education") or "none").strip().lower()
    if education not in EDUCATION_LEVELS:
        raise JobFormatError(
            f"'education' must be one of: {', '.join(EDUCATION_LEVELS)}."
        )

    return {
        "title": title,
        "required_skills": required,
        "preferred_skills": preferred,
        "min_experience_years": min_years,
        "education": education,
        "weights": _clean_weights(job.get("weights")),
    }


def _skill_part(candidate_skills, wanted):
    """Return (percentage, matched list, missing list) for a skill list."""
    if not wanted:
        return 100.0, [], []
    matched = [s for s in wanted if s in candidate_skills]
    missing = [s for s in wanted if s not in candidate_skills]
    return 100.0 * len(matched) / len(wanted), matched, missing


def _experience_part(years, minimum):
    """Percentage of the needed years the candidate has (at most 100)."""
    if minimum <= 0:
        return 100.0
    return min(years / minimum, 1.0) * 100


def _education_part(candidate_level, required_level):
    """Percentage of the needed education level the candidate has."""
    needed = EDUCATION_LEVELS[required_level]
    have = EDUCATION_LEVELS.get(candidate_level, 0)
    if needed == 0 or have >= needed:
        return 100.0
    return 100.0 * have / needed


def recommend(score, required_coverage):
    """Turn a score into a hiring recommendation."""
    if score >= 80 and required_coverage >= 70:
        return "Strongly Recommended"
    if score >= 65:
        return "Recommended"
    if score >= 50:
        return "Consider (Maybe)"
    return "Not Recommended"


def match_resume(resume, job):
    """Score one parsed resume against a job (use validate_job first)."""
    candidate_skills = {normalize_skill(s) for s in resume.get("skills", [])}
    weights = job["weights"]
    total_weight = sum(weights.values())

    req_pct, req_ok, req_missing = _skill_part(
        candidate_skills, job["required_skills"]
    )
    pref_pct, pref_ok, pref_missing = _skill_part(
        candidate_skills, job["preferred_skills"]
    )
    exp_pct = _experience_part(
        resume.get("experience_years", 0), job["min_experience_years"]
    )
    edu_pct = _education_part(
        resume.get("education", "none"), job["education"]
    )

    parts = {
        "required_skills": req_pct,
        "preferred_skills": pref_pct,
        "experience": exp_pct,
        "education": edu_pct,
    }
    breakdown = {}
    score = 0.0
    for key, pct in parts.items():
        points = pct * weights[key] / total_weight
        score += points
        breakdown[key] = {
            "percent": round(pct, 1),
            "weight": weights[key],
            "points": round(points, 1),
        }
    score = round(score, 1)

    return {
        "candidate": resume.get("name") or resume.get("file") or "Unknown",
        "file": resume.get("file"),
        "email": resume.get("email"),
        "job_title": job["title"],
        "score": score,
        "recommendation": recommend(score, req_pct),
        "breakdown": breakdown,
        "matched_required": req_ok,
        "missing_required": req_missing,
        "matched_preferred": pref_ok,
        "missing_preferred": pref_missing,
        "candidate_experience_years": resume.get("experience_years", 0),
        "required_experience_years": job["min_experience_years"],
        "candidate_education": resume.get("education", "none"),
        "required_education": job["education"],
    }
