"""Resume health checks (ATS essentials, sections, content, job tailoring).

Every check returns: category, name, status (pass / warn / fail / info),
a short detail, and a simple tip on how to fix it.
"""

import re
from collections import Counter
from pathlib import Path

from .skills_db import SKILLS

POINTS = {"pass": 1.0, "warn": 0.5, "fail": 0.0}
CATEGORIES = ["ATS essentials", "Resume sections", "Content", "Job tailoring"]
ACTION_VERBS = set(
    "built developed designed implemented created led managed analyzed"
    " analysed improved reduced increased optimized deployed automated"
    " engineered integrated trained tested launched collaborated organized"
    " organised delivered architected researched performed compared served"
    " documented detected achieved streamlined mentored coordinated"
    " established migrated configured maintained wrote drove executed"
    " spearheaded initiated resolved supported taught conducted evaluated"
    " prepared presented applied generated produced extracted processed"
    " secured visualized modeled debugged refactored scaled tracked monitored"
    .split()
)
SOFT_SKILLS = ["communication", "leadership", "problem solving", "teamwork"]
STOP = set(
    "about their there which using used with from that this have has were been"
    " into over also across based while within under between through other"
    " more such than them".split()
)
HEADINGS = {
    "experience": "experience|internship|employment",
    "projects": "project",
    "education": "education|academic",
    "skills": "skill|competenc",
    "summary": "summary|profile|objective",
}


def _check(category, name, status, detail, tip=""):
    return {
        "category": category,
        "name": name,
        "status": status,
        "detail": detail,
        "tip": tip,
    }


def find_sections(text):
    """Names of the standard sections that have a heading line."""
    found = set()
    for line in text.splitlines():
        line = line.strip().rstrip(":")
        if 0 < len(line.split()) <= 6 and (line.isupper() or line.istitle()):
            for name, pattern in HEADINGS.items():
                if re.search(pattern, line, re.IGNORECASE):
                    found.add(name)
    return found


def get_bullets(text):
    """Return the bullet points that have at least three words."""
    bullets = [
        re.sub(r"^[\s•\-*·▪]+", "", ln).strip()
        for ln in text.splitlines()
        if re.match(r"^\s*[•\-*·▪]", ln)
    ]
    return [b for b in bullets if len(b.split()) >= 3]


def _ratio_status(ratio, good, ok):
    return "pass" if ratio >= good else "warn" if ratio >= ok else "fail"


def _ats_checks(filename, size, text, parsed):
    cat, out = CATEGORIES[0], []
    ext = Path(filename).suffix.lower()
    if size > 2 * 1024 * 1024:
        out.append(
            _check(
                cat,
                "File format & size",
                "fail",
                "File is over 2 MB.",
                "Compress images or export a smaller PDF.",
            )
        )
    elif ext in (".pdf", ".docx"):
        out.append(
            _check(
                cat,
                "File format & size",
                "pass",
                f"{ext[1:].upper()} under 2 MB.",
            )
        )
    else:
        out.append(
            _check(
                cat,
                "File format & size",
                "warn",
                "Plain text file.",
                "Apply with a PDF - it keeps your formatting.",
            )
        )

    email = parsed.get("email") or ""
    local = email.split("@")[0]
    bad = len(re.findall(r"\d", local)) >= 5 or re.search(
        r"cool|hot|boy|king|sexy", local
    )
    if not email:
        out.append(
            _check(
                cat,
                "Professional email",
                "fail",
                "No email found.",
                "Add an email near the top.",
            )
        )
    elif bad:
        out.append(
            _check(
                cat,
                "Professional email",
                "warn",
                email,
                "Use a simple name-based email like"
                " firstname.lastname@gmail.com.",
            )
        )
    else:
        out.append(_check(cat, "Professional email", "pass", email))

    lowered = text.lower()
    links = [w for w in ("linkedin", "github", "portfolio") if w in lowered]
    out.append(
        _check(
            cat,
            "Profile links",
            "pass" if links else "warn",
            (
                f"Found: {', '.join(links)}."
                if links
                else "No LinkedIn or GitHub link."
            ),
            (
                ""
                if links
                else "Add your LinkedIn and GitHub links in the header."
            ),
        )
    )

    stem = Path(filename).stem.lower()
    first = (parsed.get("name") or "").split(" ")[0].lower()
    messy = re.search(r"final|copy|untitled|\(\d+\)|new", stem)
    if messy or (first and first not in stem):
        out.append(
            _check(
                cat,
                "Resume file name",
                "warn",
                Path(filename).name,
                "Rename it like Firstname_Lastname_Resume.pdf.",
            )
        )
    else:
        out.append(
            _check(cat, "Resume file name", "pass", Path(filename).name)
        )

    words = len(text.split())
    out.append(
        _check(
            cat,
            "Resume length",
            "pass" if 250 <= words <= 900 else "warn",
            f"{words} words.",
            (
                ""
                if 250 <= words <= 900
                else "Aim for 250-900 words (one to two pages)."
            ),
        )
    )
    return out


def _section_checks(text, parsed):
    cat, out = CATEGORIES[1], []
    found = find_sections(text)
    missing = [s for s in ("education", "skills") if s not in found]
    if not found & {"experience", "projects"}:
        missing.append("experience or projects")
    status = "pass" if not missing else "warn" if len(missing) == 1 else "fail"
    out.append(
        _check(
            cat,
            "Essential sections",
            status,
            f"Found: {', '.join(sorted(found)) or 'none'}.",
            f"Add: {', '.join(missing)}." if missing else "",
        )
    )

    have = [k for k in ("name", "email", "phone") if parsed.get(k)]
    out.append(
        _check(
            cat,
            "Contact information",
            _ratio_status(len(have) / 3, 1, 0.6),
            f"{len(have)} of 3 found (name, email, phone).",
            (
                ""
                if len(have) == 3
                else "Make sure name, email and phone are at the top."
            ),
        )
    )

    top = "\n".join(text.splitlines()[:8])
    at_top = bool(parsed.get("email")) and parsed["email"] in top.lower()
    out.append(
        _check(
            cat,
            "Section order",
            "pass" if at_top else "warn",
            (
                "Contact details are at the top."
                if at_top
                else "Contact not at the top."
            ),
            "" if at_top else "Start with name and contact details.",
        )
    )
    return out


def _content_checks(text, parsed):
    cat, out = CATEGORIES[2], []
    fields = [parsed.get(k) for k in ("name", "email", "phone", "skills")]
    fields += [
        parsed.get("education") != "none",
        len(find_sections(text)) >= 3,
    ]
    ratio = sum(bool(f) for f in fields) / len(fields)
    out.append(
        _check(
            cat,
            "ATS parse rate",
            _ratio_status(ratio, 0.83, 0.5),
            f"{ratio:.0%} of key details were understood.",
            (
                ""
                if ratio >= 0.83
                else "Use standard headings and a simple layout."
            ),
        )
    )

    bullets = get_bullets(text)
    if not bullets:
        out.append(
            _check(
                cat,
                "Bullet points",
                "warn",
                "No bullet points detected.",
                "Describe your work in short bullet points.",
            )
        )
        return out
    numeric = [b for b in bullets if re.search(r"\d", b)]
    plain = [b for b in bullets if b not in numeric][:2]
    tip = (
        ""
        if len(numeric) / len(bullets) >= 0.3
        else (
            "Add numbers (users, % improvement, time saved). Example to"
            " improve: "
            + plain[0][:90]
        )
    )
    out.append(
        _check(
            cat,
            "Quantified impact",
            _ratio_status(len(numeric) / len(bullets), 0.3, 0.1),
            f"{len(numeric)} of {len(bullets)} bullets contain numbers.",
            tip,
        )
    )

    strong = [
        b for b in bullets if b.split()[0].lower().strip(",.") in ACTION_VERBS
    ]
    out.append(
        _check(
            cat,
            "Action verbs",
            _ratio_status(len(strong) / len(bullets), 0.7, 0.4),
            f"{len(strong)} of {len(bullets)} bullets start with a strong"
            " verb.",
            "Start bullets with verbs like Built, Led, Reduced, Automated.",
        )
    )

    avg = sum(len(b.split()) for b in bullets) / len(bullets)
    out.append(
        _check(
            cat,
            "Bullet length",
            "pass" if 8 <= avg <= 26 else "warn",
            f"Average {avg:.0f} words per bullet.",
            "" if 8 <= avg <= 26 else "Keep bullets between 8 and 26 words.",
        )
    )

    skill_words = {w for s in SKILLS for w in s.split()}
    words = [
        w
        for w in re.findall(r"[a-z]{5,}", text.lower())
        if w not in STOP and w not in skill_words
    ]
    repeated = [
        f"{w} ({n}x)" for w, n in Counter(words).most_common(3) if n >= 6
    ]
    out.append(
        _check(
            cat,
            "Word repetition",
            "warn" if repeated else "pass",
            (
                f"Overused: {', '.join(repeated)}."
                if repeated
                else "No overused words."
            ),
            "Replace repeated words with synonyms." if repeated else "",
        )
    )
    return out


def _job_checks(parsed, match):
    cat = CATEGORIES[3]
    if not match:
        return [
            _check(
                cat,
                "Job description",
                "info",
                "No job description added.",
                "Paste a job description to see skill and keyword gaps.",
            )
        ]
    ok, miss = match["matched_required"], match["missing_required"]
    ratio = len(ok) / max(len(ok) + len(miss), 1)
    out = [
        _check(
            cat,
            "Hard skills match",
            _ratio_status(ratio, 0.7, 0.4),
            f"{len(ok)} of {len(ok) + len(miss)} job skills found.",
            (
                f"Add these if you really have them: {', '.join(miss)}."
                if miss
                else ""
            ),
        )
    ]
    soft = [s for s in SOFT_SKILLS if s in parsed.get("skills", [])]
    out.append(
        _check(
            cat,
            "Soft skills",
            "pass" if len(soft) >= 2 else "warn",
            f"Found: {', '.join(soft) or 'none'}.",
            (
                ""
                if len(soft) >= 2
                else "Show teamwork or leadership through your activities."
            ),
        )
    )
    return out


def run_checks(filename, size, text, parsed, match=None):
    """Run every check and return them as a list of dictionaries."""
    return (
        _ats_checks(filename, size, text, parsed)
        + _section_checks(text, parsed)
        + _content_checks(text, parsed)
        + _job_checks(parsed, match)
    )


def score_checks(checks):
    """Overall score and a score for each category (0-100)."""

    def percent(items):
        scored = [POINTS[c["status"]] for c in items if c["status"] in POINTS]
        return round(100 * sum(scored) / len(scored)) if scored else None

    per_category = {
        cat: percent([c for c in checks if c["category"] == cat])
        for cat in CATEGORIES
    }
    return percent(checks), per_category
