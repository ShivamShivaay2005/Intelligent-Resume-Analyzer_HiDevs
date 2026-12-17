from datetime import date

import pytest

from resume_analyzer.extractors import (
    ContactExtractor,
    EducationExtractor,
    ExperienceExtractor,
    SkillExtractor,
)
from resume_analyzer.models import EducationLevel


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Software Engineer\nPriya Sharma\np@x.com", "Priya Sharma"),
        ("Priya Sharma | Python Developer\np@x.com", "Priya Sharma"),
        ("Name: Priya Sharma\npriya@x.com", "Priya Sharma"),
        ("New Delhi, India\nPriya Sharma", "Priya Sharma"),
        ("PRIYA SHARMA, MBA\np@x.com", "Priya Sharma"),
        ("José García\nj.garcia@x.com", "José García"),
        ("Amit Nagar\namit.nagar@x.com", "Amit Nagar"),
        ("Asha\nasha@x.com", "Asha"),
        ("Resume\n12345\njohn.doe@x.com", "John Doe"),
        ("EXPERIENCE\nPriya Sharma", None),
    ],
)
def test_name(text: str, expected: str | None) -> None:
    contact = ContactExtractor()
    assert contact.name(text, contact.email(text)) == expected


def test_email_is_lower_case() -> None:
    text = "Mail: Priya.Sharma@Example.com"
    assert ContactExtractor().email(text) == "priya.sharma@example.com"
    assert ContactExtractor().email("no email") is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Call +91-98765-43210 now", "+91-98765-43210"),
        ("(987) 650-1234", "(987) 650-1234"),
        ("2019 - 2023 2015", None),
        ("Room 42", None),
    ],
)
def test_phone(text: str, expected: str | None) -> None:
    assert ContactExtractor().phone(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("JavaScript and sklearn", ("javascript", "scikit-learn")),
        ("the rest of the team excel at spring events, go!", ()),
        ("SKILLS\nLanguages: C, R, Go", ("c", "go", "r")),
        ("SKILLS\nexcel, rest", ("excel", "rest api")),
        ("Built REST services with React", ("react", "rest api")),
    ],
)
def test_skills(text: str, expected: tuple[str, ...]) -> None:
    assert SkillExtractor().extract(text) == expected


def test_job_skills_outside_the_list_are_found() -> None:
    found = SkillExtractor().extract("Used Rhino-3D.", ["Rhino 3D", "Loom"])
    assert found == ("rhino 3d",)


@pytest.mark.parametrize(
    "dates",
    [
        "Jan 2021 - Dec 2022",
        "01/2021 - 12/2022",
        "2021-01 to 2022-12",
        "Jan '21 – Dec '22",
        "01/01/2021 - 31/12/2022",
        "January 2021 to December 2022",
        "2021 - 2022",
        "Jan 2021 - Dec 2021\nJun 2021 - Dec 2022",
    ],
)
def test_date_formats_and_overlaps(dates: str) -> None:
    extractor = ExperienceExtractor(today=date(2026, 1, 1))
    assert extractor.years_from_dates(dates) == pytest.approx(2.0)


@pytest.mark.parametrize(
    ("dates", "expected"),
    [
        ("Jan 2020 - Present", 2.0),
        ("2030 - 2035", 0.0),
        ("Jan '98 - Dec '98", 1.0),
    ],
)
def test_dates_compared_with_today(dates: str, expected: float) -> None:
    extractor = ExperienceExtractor(today=date(2021, 12, 1))
    assert extractor.years_from_dates(dates) == pytest.approx(expected)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("I have 6 years of experience", 6.0),
        ("five years of experience", 5.0),
        ("6 months of experience", 0.5),
        ("Joined a company with 20 years of experience", 0.0),
        ("Relevant Experience\nJan 2021 - Dec 2022", 2.0),
        ("WORK EXPERIENCE & INTERNSHIPS\nJan 2021 - Dec 2022", 2.0),
        ("EDUCATION\nJan 2018 - Dec 2021", 0.0),
        (
            "EXPERIENCE\nJan 2021 - Dec 2021\nKey Achievements:\n- Won\n"
            "Jan 2022 - Dec 2022\nCERTIFICATIONS\n2010 - 2019",
            2.0,
        ),
    ],
)
def test_experience(text: str, expected: float) -> None:
    assert ExperienceExtractor().extract(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("B.Des in Communication Design", EducationLevel.BACHELOR),
        ("BBA, 2020", EducationLevel.BACHELOR),
        ("BS in Physics, Boston, MA", EducationLevel.BACHELOR),
        ("MS in Computer Science", EducationLevel.MASTER),
        ("Certified Scrum Master, MS Office", EducationLevel.NONE),
        ("Diploma in Design", EducationLevel.DIPLOMA),
        ("B.Sc and Ph.D. in Physics", EducationLevel.PHD),
    ],
)
def test_education(text: str, expected: EducationLevel) -> None:
    assert EducationExtractor().extract(f"EDUCATION\n{text}") is expected
