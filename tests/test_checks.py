import pytest

from resume_analyzer.checks import (
    MAX_FILE_SIZE,
    CheckContext,
    CheckReport,
    ResumeChecker,
    Status,
)
from resume_analyzer.matcher import ResumeMatcher
from resume_analyzer.models import Job, Resume

GOOD_BULLET = "- Built 3 Python services that cut report time by 40% overall"


def run(text: str, resume: Resume, job: Job | None = None) -> CheckReport:
    match = ResumeMatcher().match(resume, job) if job else None
    return ResumeChecker().run(
        CheckContext(resume.file, len(text), text, resume, match)
    )


def statuses(report: CheckReport) -> dict[str, Status]:
    return {check.name: check.status for check in report.checks}


def test_fifteen_checks_with_a_job(
    priya_text: str, priya: Resume, job: Job
) -> None:
    report = run(priya_text, priya, job)
    assert len(report.checks) == 15
    assert 0 <= report.overall <= 100
    assert all(score is not None for score in report.categories.values())
    assert f"Resume score: {report.overall}/100" in report.to_text()


def test_job_is_not_scored_without_a_description(
    priya_text: str, priya: Resume
) -> None:
    report = run(priya_text, priya)
    assert report.categories["Job tailoring"] is None
    assert statuses(report)["Job description"] is Status.INFO


def test_weak_resume_gets_fixes_with_failures_first() -> None:
    report = run("hello world", Resume(file="final.txt"))
    found = statuses(report)
    assert found["Professional email"] is Status.FAIL
    assert found["Essential sections"] is Status.FAIL
    assert found["Resume file name"] is Status.WARN
    assert found["Bullet points"] is Status.WARN
    order = [check.status for check in report.to_fix]
    assert order == sorted(order, key=lambda s: s is not Status.FAIL)


@pytest.mark.parametrize(
    ("bullet", "name", "expected"),
    [
        (GOOD_BULLET, "Quantified impact", Status.PASS),
        (GOOD_BULLET, "Action verbs", Status.PASS),
        (GOOD_BULLET, "Bullet length", Status.PASS),
        ("- Was doing some work", "Quantified impact", Status.FAIL),
        ("- Was doing some work", "Action verbs", Status.FAIL),
        ("- Was doing some work", "Bullet length", Status.WARN),
        ("- " + "shipment " * 8, "Word repetition", Status.WARN),
    ],
)
def test_bullets(bullet: str, name: str, expected: Status) -> None:
    assert statuses(run(bullet, Resume(file="a.txt")))[name] is expected


def test_file_rules() -> None:
    checker = ResumeChecker()
    for name, size, expected in (
        ("asha.pdf", 10, Status.PASS),
        ("asha.txt", 10, Status.WARN),
        ("asha.pdf", MAX_FILE_SIZE + 1, Status.FAIL),
    ):
        context = CheckContext(name, size, "text", Resume(file=name))
        report = checker.run(context)
        assert statuses(report)["File format & size"] is expected
