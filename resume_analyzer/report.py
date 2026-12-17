"""Plain-language reports for recruiters."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from .models import MatchResult, Resume, ShortlistRow

PART_LABELS = {
    "required_skills": "Required skills",
    "preferred_skills": "Preferred skills",
    "experience": "Experience",
    "education": "Education",
}


class ReportBuilder:
    """Writes the candidate report and the ranked shortlist."""

    def __init__(self, width: int = 64) -> None:
        self._line = "=" * width
        self._thin = "-" * width

    @staticmethod
    def _join(items: Sequence[str]) -> str:
        return ", ".join(items) if items else "None"

    def reasons(self, result: MatchResult) -> list[str]:
        """Short, readable reasons behind the recommendation."""
        found, missing = result.matched_required, result.missing_required
        reasons = [
            f"Has {len(found)} of {len(found) + len(missing)} required skills."
        ]
        if missing:
            reasons.append(f"Missing key skills: {self._join(missing)}.")
        have = result.candidate_experience_years
        need = result.required_experience_years
        if need > 0 and have >= need:
            reasons.append(
                f"Experience ({have} yrs) meets the {need:g}-year requirement."
            )
        elif need > 0:
            reasons.append(
                f"Experience ({have} yrs) is {need - have:.1f} yrs short of"
                f" the {need:g}-year requirement."
            )
        if result.matched_preferred:
            bonus = self._join(result.matched_preferred)
            reasons.append(f"Bonus skills: {bonus}.")
        return reasons

    def candidate_report(self, resume: Resume, result: MatchResult) -> str:
        """Build the full analysis report for one candidate."""
        lines = [
            self._line,
            "CANDIDATE ANALYSIS REPORT",
            self._line,
            f"Job applied for : {result.job_title}",
            f"Candidate       : {resume.name or 'Unknown'}",
            f"Email           : {resume.email or 'Not found'}",
            f"Phone           : {resume.phone or 'Not found'}",
            f"Source file     : {resume.file}",
            self._thin,
            f"MATCH SCORE     : {result.score} / 100",
            f"RECOMMENDATION  : {result.recommendation.value}",
            self._thin,
            "Score breakdown",
        ]
        for key, part in result.breakdown.items():
            lines.append(
                f"  {PART_LABELS.get(key, key):<17} {part.percent:>5}% match"
                f"  ->  {part.points:>5} points (out of {part.weight:g})"
            )
        lines += [
            self._thin,
            "Skills",
            f"  Required - matched : {self._join(result.matched_required)}",
            f"  Required - missing : {self._join(result.missing_required)}",
            f"  Preferred - matched: {self._join(result.matched_preferred)}",
            f"  Preferred - missing: {self._join(result.missing_preferred)}",
            self._thin,
            "Experience and education",
            (
                f"  Experience : {result.candidate_experience_years} yrs "
                f"(needs {result.required_experience_years:g})"
            ),
            (
                f"  Education  : {result.candidate_education.label} "
                f"(needs {result.required_education.label})"
            ),
            self._thin,
            "Why this recommendation",
        ]
        lines += [f"  - {reason}" for reason in self.reasons(result)]
        if resume.warnings:
            lines += [
                self._thin,
                "Parsing notes (please check the resume manually)",
            ]
            lines += [f"  ! {warning}" for warning in resume.warnings]
        lines.append(self._line)
        return "\n".join(lines)

    def shortlist(self, rows: Iterable[ShortlistRow], job_title: str) -> str:
        """Build the ranking table of all candidates, best first."""
        ranked = sorted(rows, key=lambda row: row.score, reverse=True)
        lines = [
            self._line,
            f"SHORTLIST SUMMARY - {job_title}",
            self._line,
            f"{'Rank':<5}{'Candidate':<24}{'Score':>7}   Recommendation",
            self._thin,
        ]
        for rank, row in enumerate(ranked, 1):
            lines.append(
                f"{rank:<5}{row.candidate[:23]:<24}{row.score:>7}"
                f"   {row.recommendation}"
            )
        lines += [
            self._thin,
            f"Total candidates analysed: {len(ranked)}",
            self._line,
        ]
        return "\n".join(lines)
