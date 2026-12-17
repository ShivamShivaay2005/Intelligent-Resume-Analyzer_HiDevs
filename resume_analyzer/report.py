"""Plain-language reports for recruiters."""

LINE = "=" * 64
THIN = "-" * 64

LABELS = {
    "required_skills": "Required skills",
    "preferred_skills": "Preferred skills",
    "experience": "Experience",
    "education": "Education",
}


def _list(items):
    return ", ".join(items) if items else "None"


def _reasons(result):
    """Short, human-readable reasons behind the recommendation."""
    reasons = []
    ok, missing = result["matched_required"], result["missing_required"]
    total = len(ok) + len(missing)
    if total:
        reasons.append(f"Has {len(ok)} of {total} required skills.")
    if missing:
        reasons.append(f"Missing key skills: {_list(missing)}.")
    have = result["candidate_experience_years"]
    need = result["required_experience_years"]
    if need > 0:
        if have >= need:
            reasons.append(
                f"Experience ({have} yrs) meets the {need:g}-year requirement."
            )
        else:
            gap = need - have
            reasons.append(
                f"Experience ({have} yrs) is {gap:.1f} yrs short of the"
                f" {need:g}-year requirement."
            )
    if result["matched_preferred"]:
        reasons.append(f"Bonus skills: {_list(result['matched_preferred'])}.")
    return reasons


def build_report(resume, result):
    """Build the full analysis report for one candidate."""
    lines = [
        LINE,
        "CANDIDATE ANALYSIS REPORT",
        LINE,
        f"Job applied for : {result['job_title']}",
        f"Candidate       : {resume.get('name') or 'Unknown'}",
        f"Email           : {resume.get('email') or 'Not found'}",
        f"Phone           : {resume.get('phone') or 'Not found'}",
        f"Source file     : {resume.get('file')}",
        THIN,
        f"MATCH SCORE     : {result['score']} / 100",
        f"RECOMMENDATION  : {result['recommendation']}",
        THIN,
        "Score breakdown",
    ]
    for key, label in LABELS.items():
        part = result["breakdown"][key]
        lines.append(
            f"  {label:<17} {part['percent']:>5}% match  ->  "
            f"{part['points']:>5} points (out of {part['weight']})"
        )
    lines += [
        THIN,
        "Skills",
        f"  Required - matched : {_list(result['matched_required'])}",
        f"  Required - missing : {_list(result['missing_required'])}",
        f"  Preferred - matched: {_list(result['matched_preferred'])}",
        f"  Preferred - missing: {_list(result['missing_preferred'])}",
        THIN,
        "Experience and education",
        (
            f"  Experience : {result['candidate_experience_years']} yrs "
            f"(needs {result['required_experience_years']:g})"
        ),
        (
            f"  Education  : {result['candidate_education']} "
            f"(needs {result['required_education']})"
        ),
        THIN,
        "Why this recommendation",
    ]
    lines += [f"  - {reason}" for reason in _reasons(result)]
    if resume.get("warnings"):
        lines += [THIN, "Parsing notes (please check the resume manually)"]
        lines += [f"  ! {w}" for w in resume["warnings"]]
    lines.append(LINE)
    return "\n".join(lines)


def build_summary(results, job_title):
    """Ranking table of all candidates, best first."""
    ranked = sorted(results, key=lambda r: r["score"], reverse=True)
    lines = [
        LINE,
        f"SHORTLIST SUMMARY - {job_title}",
        LINE,
        f"{'Rank':<5}{'Candidate':<24}{'Score':>7}   Recommendation",
        THIN,
    ]
    for rank, r in enumerate(ranked, 1):
        name = str(r["candidate"])[:23]
        lines.append(
            f"{rank:<5}{name:<24}{r['score']:>7}   {r['recommendation']}"
        )
    lines += [THIN, f"Total candidates analysed: {len(ranked)}", LINE]
    return "\n".join(lines)
