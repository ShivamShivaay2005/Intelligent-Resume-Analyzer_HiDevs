"""Resume health checks (ATS essentials, sections, content, job match).

Each group of checks is a class. Every check has a status, a short detail
and a simple tip on how to fix it.
"""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import ClassVar

from .models import EducationLevel, MatchResult, Resume
from .skills_db import SKILLS

MAX_FILE_SIZE = 2 * 1024 * 1024
ACTION_VERBS = set(
    "built developed designed implemented created led managed analyzed"
    " analysed improved reduced increased optimized deployed automated"
    " engineered integrated trained tested launched collaborated organized"
    " organised delivered architected researched performed compared served"
    " documented detected achieved streamlined mentored coordinated"
    " established migrated configured maintained wrote drove executed"
    " spearheaded initiated resolved supported taught conducted evaluated"
    " prepared presented applied generated produced extracted processed"
    " secured visualized modeled debugged refactored scaled tracked"
    " monitored".split()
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


class Status(str, Enum):
    """Outcome of one check."""

    PASS = "pass"  # noqa: S105
    WARN = "warn"
    FAIL = "fail"
    INFO = "info"  # shown, but not scored

    @classmethod
    def from_ratio(cls, ratio: float, good: float, fair: float) -> Status:
        """Turn a share (0 to 1) into a status."""
        if ratio >= good:
            return cls.PASS
        return cls.WARN if ratio >= fair else cls.FAIL


POINTS = {Status.PASS: 1.0, Status.WARN: 0.5, Status.FAIL: 0.0}


@dataclass(frozen=True)
class Check:
    """The result of one check. The tip is empty when nothing is wrong."""

    category: str
    name: str
    status: Status
    detail: str
    tip: str = ""


@dataclass(frozen=True)
class CheckContext:
    """Everything the checks may look at."""

    filename: str
    size: int
    text: str
    resume: Resume
    match: MatchResult | None = None


@dataclass(frozen=True)
class CheckReport:
    """All checks with the overall score and a score for each category."""

    checks: tuple[Check, ...]
    overall: int
    categories: dict[str, int | None]

    @property
    def to_fix(self) -> list[Check]:
        """Checks that need work, failures first."""
        todo = [
            check
            for check in self.checks
            if check.tip and check.status in (Status.FAIL, Status.WARN)
        ]
        return sorted(todo, key=lambda c: c.status is not Status.FAIL)

    def to_text(self) -> str:
        """Plain-text checklist for downloading."""
        lines = [f"Resume score: {self.overall}/100", ""]
        lines += [
            f"[{c.status.value.upper()}] {c.name}: {c.detail} {c.tip}".rstrip()
            for c in self.checks
        ]
        return "\n".join(lines)


def find_sections(text: str) -> set[str]:
    """Names of the standard sections that have a heading line."""
    found = set()
    for raw_line in text.splitlines():
        line = raw_line.strip().rstrip(":")
        if 0 < len(line.split()) <= 6 and (line.isupper() or line.istitle()):
            for name, pattern in HEADINGS.items():
                if re.search(pattern, line, re.IGNORECASE):
                    found.add(name)
    return found


def get_bullets(text: str) -> list[str]:
    """Return the bullet points that have at least three words."""
    bullets = [
        re.sub(r"^[\s•\-*·▪]+", "", line).strip()
        for line in text.splitlines()
        if re.match(r"^\s*[•\-*·▪]", line)
    ]
    return [bullet for bullet in bullets if len(bullet.split()) >= 3]


class CheckGroup(ABC):
    """A category of related checks."""

    category: ClassVar[str]

    @abstractmethod
    def run(self, context: CheckContext) -> list[Check]:
        """Return the result of every check in this group."""

    def _check(
        self, name: str, status: Status, detail: str, tip: str = ""
    ) -> Check:
        """Build a check; the tip is kept only when something is wrong."""
        shown = "" if status is Status.PASS else tip
        return Check(self.category, name, status, detail, shown)


class AtsChecks(CheckGroup):
    """Can an applicant tracking system open and file this resume?"""

    category = "ATS essentials"

    def run(self, context: CheckContext) -> list[Check]:
        """Check the file, email, links, file name and length."""
        return [
            self._file(context),
            self._email(context),
            self._links(context),
            self._file_name(context),
            self._length(context),
        ]

    def _file(self, context: CheckContext) -> Check:
        name = "File format & size"
        extension = Path(context.filename).suffix.lower()
        if context.size > MAX_FILE_SIZE:
            return self._check(
                name,
                Status.FAIL,
                "File is over 2 MB.",
                "Compress images or export a smaller PDF.",
            )
        if extension in (".pdf", ".docx"):
            detail = f"{extension[1:].upper()} under 2 MB."
            return self._check(name, Status.PASS, detail)
        return self._check(
            name,
            Status.WARN,
            "Plain text file.",
            "Apply with a PDF - it keeps your formatting.",
        )

    def _email(self, context: CheckContext) -> Check:
        name, email = "Professional email", context.resume.email
        if not email:
            return self._check(
                name,
                Status.FAIL,
                "No email found.",
                "Add an email near the top.",
            )
        local = email.split("@")[0]
        informal = len(re.findall(r"\d", local)) >= 5 or re.search(
            r"cool|hot|boy|king|sexy", local
        )
        return self._check(
            name,
            Status.WARN if informal else Status.PASS,
            email,
            "Use a simple name-based email like firstname.lastname@gmail.com.",
        )

    def _links(self, context: CheckContext) -> Check:
        lowered = context.text.lower()
        links = [
            site
            for site in ("linkedin", "github", "portfolio")
            if site in lowered
        ]
        return self._check(
            "Profile links",
            Status.PASS if links else Status.WARN,
            (
                f"Found: {', '.join(links)}."
                if links
                else "No LinkedIn or GitHub link."
            ),
            "Add your LinkedIn and GitHub links in the header.",
        )

    def _file_name(self, context: CheckContext) -> Check:
        path = Path(context.filename)
        stem = path.stem.lower()
        first_name = (context.resume.name or "").split(" ")[0].lower()
        messy = re.search(r"final|copy|untitled|\(\d+\)|new", stem)
        bad = bool(messy) or (bool(first_name) and first_name not in stem)
        return self._check(
            "Resume file name",
            Status.WARN if bad else Status.PASS,
            path.name,
            "Rename it like Firstname_Lastname_Resume.pdf.",
        )

    def _length(self, context: CheckContext) -> Check:
        words = len(context.text.split())
        return self._check(
            "Resume length",
            Status.PASS if 250 <= words <= 900 else Status.WARN,
            f"{words} words.",
            "Aim for 250-900 words (one to two pages).",
        )


class SectionChecks(CheckGroup):
    """Are the expected sections and contact details there?"""

    category = "Resume sections"

    def run(self, context: CheckContext) -> list[Check]:
        """Check sections, contact details and their order."""
        return [
            self._essentials(context),
            self._contact(context),
            self._order(context),
        ]

    def _essentials(self, context: CheckContext) -> Check:
        found = find_sections(context.text)
        missing = [s for s in ("education", "skills") if s not in found]
        if not found & {"experience", "projects"}:
            missing.append("experience or projects")
        status = Status.PASS
        if missing:
            status = Status.WARN if len(missing) == 1 else Status.FAIL
        return self._check(
            "Essential sections",
            status,
            f"Found: {', '.join(sorted(found)) or 'none'}.",
            f"Add: {', '.join(missing)}.",
        )

    def _contact(self, context: CheckContext) -> Check:
        resume = context.resume
        have = sum(map(bool, (resume.name, resume.email, resume.phone)))
        return self._check(
            "Contact information",
            Status.from_ratio(have / 3, 1, 0.6),
            f"{have} of 3 found (name, email, phone).",
            "Make sure name, email and phone are at the top.",
        )

    def _order(self, context: CheckContext) -> Check:
        top = "\n".join(context.text.splitlines()[:8]).lower()
        email = context.resume.email
        at_top = email is not None and email in top
        return self._check(
            "Section order",
            Status.PASS if at_top else Status.WARN,
            (
                "Contact details are at the top."
                if at_top
                else "Contact not at the top."
            ),
            "Start with name and contact details.",
        )


class ContentChecks(CheckGroup):
    """Is the writing specific, active and easy to read?"""

    category = "Content"

    def run(self, context: CheckContext) -> list[Check]:
        """Check how much was understood, the bullets and the wording."""
        bullets = get_bullets(context.text)
        if not bullets:
            return [
                self._parse_rate(context),
                self._check(
                    "Bullet points",
                    Status.WARN,
                    "No bullet points detected.",
                    "Describe your work in short bullet points.",
                ),
            ]
        return [
            self._parse_rate(context),
            self._numbers(bullets),
            self._verbs(bullets),
            self._bullet_length(bullets),
            self._repetition(context.text),
        ]

    def _parse_rate(self, context: CheckContext) -> Check:
        resume = context.resume
        fields = [
            bool(resume.name),
            bool(resume.email),
            bool(resume.phone),
            bool(resume.skills),
            resume.education is not EducationLevel.NONE,
            len(find_sections(context.text)) >= 3,
        ]
        ratio = sum(fields) / len(fields)
        return self._check(
            "ATS parse rate",
            Status.from_ratio(ratio, 0.83, 0.5),
            f"{ratio:.0%} of key details were understood.",
            "Use standard headings and a simple layout.",
        )

    def _numbers(self, bullets: Sequence[str]) -> Check:
        plain = [b for b in bullets if not re.search(r"\d", b)]
        count = len(bullets) - len(plain)
        tip = "Add numbers (users, % improvement, time saved)."
        if plain:
            tip += f" Example to improve: {plain[0][:90]}"
        return self._check(
            "Quantified impact",
            Status.from_ratio(count / len(bullets), 0.3, 0.1),
            f"{count} of {len(bullets)} bullets contain numbers.",
            tip,
        )

    def _verbs(self, bullets: Sequence[str]) -> Check:
        strong = sum(
            b.split()[0].lower().strip(",.") in ACTION_VERBS for b in bullets
        )
        return self._check(
            "Action verbs",
            Status.from_ratio(strong / len(bullets), 0.7, 0.4),
            f"{strong} of {len(bullets)} bullets start with a strong verb.",
            "Start bullets with verbs like Built, Led, Reduced, Automated.",
        )

    def _bullet_length(self, bullets: Sequence[str]) -> Check:
        average = sum(len(b.split()) for b in bullets) / len(bullets)
        return self._check(
            "Bullet length",
            Status.PASS if 8 <= average <= 26 else Status.WARN,
            f"Average {average:.0f} words per bullet.",
            "Keep bullets between 8 and 26 words.",
        )

    def _repetition(self, text: str) -> Check:
        skill_words = {word for skill in SKILLS for word in skill.split()}
        words = [
            word
            for word in re.findall(r"[a-z]{5,}", text.lower())
            if word not in STOP and word not in skill_words
        ]
        repeated = [
            f"{word} ({count}x)"
            for word, count in Counter(words).most_common(3)
            if count >= 6
        ]
        return self._check(
            "Word repetition",
            Status.WARN if repeated else Status.PASS,
            (
                f"Overused: {', '.join(repeated)}."
                if repeated
                else "No overused words."
            ),
            "Replace repeated words with synonyms.",
        )


class JobChecks(CheckGroup):
    """Does the resume fit the job description?"""

    category = "Job tailoring"

    def run(self, context: CheckContext) -> list[Check]:
        """Check job skills, or ask for a job description."""
        if context.match is None:
            return [
                self._check(
                    "Job description",
                    Status.INFO,
                    "No job description added.",
                    "Paste a job description to see skill and keyword gaps.",
                )
            ]
        found = context.match.matched_required
        missing = context.match.missing_required
        total = len(found) + len(missing)
        soft = [s for s in SOFT_SKILLS if s in context.resume.skills]
        return [
            Check(
                self.category,
                "Hard skills match",
                Status.from_ratio(len(found) / max(total, 1), 0.7, 0.4),
                f"{len(found)} of {total} job skills found.",
                (
                    f"Add these if you really have them: {', '.join(missing)}."
                    if missing
                    else ""
                ),
            ),
            self._check(
                "Soft skills",
                Status.PASS if len(soft) >= 2 else Status.WARN,
                f"Found: {', '.join(soft) or 'none'}.",
                "Show teamwork or leadership through your activities.",
            ),
        ]


class ResumeChecker:
    """Runs every group of checks and works out the scores."""

    def __init__(self, groups: Sequence[CheckGroup] | None = None) -> None:
        self._groups = groups or (
            AtsChecks(),
            SectionChecks(),
            ContentChecks(),
            JobChecks(),
        )

    def run(self, context: CheckContext) -> CheckReport:
        """Return all results with scores from 0 to 100."""
        results = {g.category: g.run(context) for g in self._groups}
        checks = tuple(c for group in results.values() for c in group)
        return CheckReport(
            checks=checks,
            overall=self._percent(checks) or 0,
            categories={
                name: self._percent(group) for name, group in results.items()
            },
        )

    @staticmethod
    def _percent(checks: Iterable[Check]) -> int | None:
        """Average points as a percentage, or None if nothing is scored."""
        scored = [POINTS[c.status] for c in checks if c.status in POINTS]
        return round(100 * sum(scored) / len(scored)) if scored else None
