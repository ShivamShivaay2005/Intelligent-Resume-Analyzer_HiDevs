"""Unit tests. Run from the project folder:

python -m unittest discover -s tests -t .
"""

import contextlib
import io
import tempfile
import unittest
from datetime import date
from pathlib import Path

from main import main
from resume_analyzer.application_kit import build_application_kit
from resume_analyzer.checks import run_checks, score_checks
from resume_analyzer.errors import (
    JobFormatError, JSONStorageError, ResumeReadError)
from resume_analyzer.game import build_game_html, skill_levels
from resume_analyzer.matcher import (
    job_skills, match_resume, recommend, validate_job)
from resume_analyzer.parser import (
    extract_education, extract_email, extract_experience_years,
    extract_name, extract_phone, extract_skills, parse_resume_file,
    parse_resume_text, read_resume_text, years_from_date_ranges)
from resume_analyzer.storage import load_json, load_results, save_json

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "sample_data"
JOB = {
    "title": "Python Developer",
    "required_skills": ["python", "sql", "git"],
    "preferred_skills": ["docker"],
    "min_experience_years": 2,
    "education": "bachelor",
}


class ParserTests(unittest.TestCase):
    def test_email_and_name(self):
        text = "Priya Sharma\nPriya.Sharma@Example.com\n"
        self.assertEqual(extract_email(text), "priya.sharma@example.com")
        self.assertEqual(extract_name(text), "Priya Sharma")

    def test_name_falls_back_to_email(self):
        self.assertEqual(
            extract_name("Resume\n12345", "john.doe@x.com"), "John Doe"
        )

    def test_skills_use_word_boundaries(self):
        found = extract_skills("I know JavaScript and sklearn, plus node.js.")
        self.assertIn("javascript", found)
        self.assertIn("scikit-learn", found)
        self.assertNotIn("java", found)

    def test_date_ranges_ignore_overlap(self):
        text = "Jan 2020 - Dec 2020\nJun 2020 - Dec 2021"
        self.assertAlmostEqual(years_from_date_ranges(text), 2.0, places=2)

    def test_present_uses_today(self):
        years = years_from_date_ranges(
            "Jan 2020 - Present", today=date(2021, 12, 1)
        )
        self.assertAlmostEqual(years, 2.0, places=2)

    def test_stated_years(self):
        self.assertEqual(
            extract_experience_years("I have 6 years of experience"), 6.0
        )

    def test_sample_resume(self):
        parsed = parse_resume_file(SAMPLES / "resumes" / "priya_sharma.txt")
        self.assertEqual(parsed["name"], "Priya Sharma")
        self.assertEqual(parsed["education"], "bachelor")
        self.assertIn("python", parsed["skills"])
        self.assertGreaterEqual(parsed["experience_years"], 5)
        self.assertTrue(parsed["phone"])

    def test_warnings_for_thin_resume(self):
        parsed = parse_resume_text("hello world")
        self.assertTrue(parsed["warnings"])


class ParserEdgeCaseTests(unittest.TestCase):
    """Resume formats that earlier versions read wrongly."""

    def test_names(self):
        cases = {
            "Software Engineer\nPriya Sharma\np@x.com": "Priya Sharma",
            "Priya Sharma | Python Developer\np@x.com": "Priya Sharma",
            "Name: Priya Sharma\npriya@x.com": "Priya Sharma",
            "New Delhi, India\nPriya Sharma": "Priya Sharma",
            "PRIYA SHARMA, MBA\np@x.com": "Priya Sharma",
            "José García\nj.garcia@x.com": "José García",
            "Amit Nagar\namit.nagar@x.com": "Amit Nagar",
            "Sawarn\nsawarn@x.com": "Sawarn",
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                name = extract_name(text, extract_email(text))
                self.assertEqual(name, expected)

    def test_everyday_words_are_not_skills(self):
        text = "I led the rest of the team and excel at spring events, go!"
        self.assertEqual(extract_skills(text), [])

    def test_short_skills_are_found_in_lists(self):
        found = extract_skills("SKILLS\nLanguages: C, R, Go\nexcel, rest")
        self.assertEqual(found, ["c", "excel", "go", "r", "rest api"])

    def test_job_skills_outside_the_list_are_found(self):
        text = "Used Rhino-3D and weaving looms."
        self.assertEqual(extract_skills(text, ["Rhino 3D"]), ["rhino 3d"])

    def test_date_formats(self):
        for dates in (
            "Jan 2021 - Dec 2022", "01/2021 - 12/2022", "2021-01 to 2022-12",
            "Jan '21 – Dec '22", "01/01/2021 - 31/12/2022",
            "January 2021 to December 2022",
        ):
            with self.subTest(dates=dates):
                years = years_from_date_ranges(dates, date(2026, 1, 1))
                self.assertAlmostEqual(years, 2.0, places=2)

    def test_experience_headings(self):
        for heading in (
            "Relevant Experience", "WORK EXPERIENCE & INTERNSHIPS",
            "Employment History:", "## Professional Experience",
        ):
            with self.subTest(heading=heading):
                text = f"{heading}\nJan 2021 - Dec 2022"
                self.assertEqual(extract_experience_years(text), 2.0)

    def test_sub_headings_stay_inside_a_job(self):
        text = (
            "EXPERIENCE\nJan 2021 - Dec 2021\nKey Achievements:\n- Won\n"
            "Jan 2022 - Dec 2022\nCERTIFICATIONS\n2010 - 2019"
        )
        self.assertEqual(extract_experience_years(text), 2.0)

    def test_stated_experience(self):
        cases = {
            "five years of experience": 5.0,
            "6 months of experience": 0.5,
            "Joined a company with 20 years of experience": 0.0,
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(extract_experience_years(text), expected)

    def test_future_dates_do_not_count(self):
        years = years_from_date_ranges("2030 - 2035", date(2026, 1, 1))
        self.assertEqual(years, 0)

    def test_degrees(self):
        cases = {
            "B.Des in Communication Design": "bachelor",
            "BBA, 2020": "bachelor",
            "B.A. Economics": "bachelor",
            "BS in Physics, Boston, MA": "bachelor",
            "MS in Computer Science": "master",
            "Certified Scrum Master, MS Office": "none",
            "Ph.D. in Physics": "phd",
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                found = extract_education(f"EDUCATION\n{text}")
                self.assertEqual(found, expected)

    def test_phone_is_not_a_year_range(self):
        self.assertIsNone(extract_phone("2019 - 2023 2015"))
        self.assertEqual(extract_phone("(987) 650-1234"), "(987) 650-1234")


class FileErrorTests(unittest.TestCase):
    def test_missing_file(self):
        with self.assertRaises(ResumeReadError):
            read_resume_text("nope.txt")

    def test_bad_extension(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "resume.exe"
            bad.write_text("x")
            with self.assertRaises(ResumeReadError):
                read_resume_text(bad)

    def test_empty_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp) / "empty.txt"
            empty.write_text("   \n")
            with self.assertRaises(ResumeReadError):
                read_resume_text(empty)


class MatcherTests(unittest.TestCase):
    def test_perfect_match_scores_100(self):
        resume = {
            "skills": ["python", "sql", "git", "docker"],
            "experience_years": 5,
            "education": "master",
        }
        result = match_resume(resume, validate_job(JOB))
        self.assertEqual(result["score"], 100.0)
        self.assertEqual(result["recommendation"], "Strongly Recommended")

    def test_empty_resume_scores_zero_ish(self):
        result = match_resume(
            {"skills": [], "experience_years": 0, "education": "none"},
            validate_job(JOB),
        )
        self.assertEqual(result["score"], 0.0)
        self.assertEqual(result["recommendation"], "Not Recommended")

    def test_score_always_between_0_and_100(self):
        for skills in ([], ["python"], ["python", "sql", "git", "docker"]):
            r = match_resume(
                {"skills": skills, "experience_years": 99, "education": "phd"},
                validate_job(JOB),
            )
            self.assertTrue(0 <= r["score"] <= 100)

    def test_skill_aliases_match(self):
        job = dict(JOB, required_skills=["scikit-learn"])
        r = match_resume(
            {
                "skills": ["sklearn"],
                "experience_years": 5,
                "education": "bachelor",
            },
            validate_job(job),
        )
        self.assertEqual(r["missing_required"], [])

    def test_recommendation_bands(self):
        self.assertEqual(recommend(85, 100), "Strongly Recommended")
        self.assertEqual(recommend(85, 40), "Recommended")
        self.assertEqual(recommend(55, 50), "Consider (Maybe)")
        self.assertEqual(recommend(20, 0), "Not Recommended")

    def test_bad_jobs_are_rejected(self):
        for bad in (
            {},
            {"title": "x"},
            dict(JOB, min_experience_years="abc"),
            dict(JOB, education="wizard"),
            "not a dict",
        ):
            with self.assertRaises(JobFormatError):
                validate_job(bad)


class JobEdgeCaseTests(unittest.TestCase):
    def test_designer_is_matched_fairly(self):
        job = validate_job({
            "title": "UI Designer",
            "required_skills": ["Figma", "Procreate"],
            "education": "bachelor",
        })
        resume = parse_resume_text(
            "Asha Rao\nSKILLS\nFigma, Procreate\nEDUCATION\nB.Des",
            extra_skills=job_skills(job),
        )
        self.assertEqual(match_resume(resume, job)["score"], 100.0)

    def test_bad_numbers_and_weights_are_rejected(self):
        for change in (
            {"weights": "abc"}, {"weights": {"experience": -50}},
            {"weights": {"experience": "high"}}, {"weights": {"hobby": 5}},
            {"min_experience_years": float("nan")},
            {"min_experience_years": -1}, {"required_skills": ["", " "]},
            {"required_skills": [None]}, {"title": None},
        ):
            with self.subTest(change=change):
                with self.assertRaises(JobFormatError):
                    validate_job(dict(JOB, **change))


class CommandLineTests(unittest.TestCase):
    def run_main(self, *args):
        """Run the tool quietly and return its exit code."""
        with contextlib.redirect_stdout(io.StringIO()):
            with contextlib.redirect_stderr(io.StringIO()):
                return main([str(arg) for arg in args])

    def test_batch_with_same_names_and_a_bad_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            resumes, out = Path(tmp) / "in", Path(tmp) / "out"
            resumes.mkdir()
            for number in (1, 2):
                (resumes / f"{number}.txt").write_text(
                    f"Priya Sharma\npriya{number}@x.com\nPython"
                )
            (resumes / "broken.pdf").write_text("junk")
            job = SAMPLES / "job.json"
            code = self.run_main(
                "--resumes", resumes, "--job", job, "--out", out
            )
            self.assertEqual(code, 0)
            self.assertEqual(len(list((out / "reports").iterdir())), 2)
            self.assertEqual(len(list((out / "parsed").iterdir())), 2)
            saved = load_results(out / "results.json")
            self.assertEqual(len(saved["results"]), 2)
            self.assertEqual(saved["failures"][0]["file"], "broken.pdf")

    def test_wrong_results_files_give_an_error_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            for data in (b"[1, 2]", b'{"results": [{}]}', b"\xff\xfebad"):
                path.write_bytes(data)
                with self.subTest(data=data):
                    self.assertEqual(self.run_main("--load-results", path), 1)


class StorageTests(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "deep" / "data.json"
            save_json({"a": [1, 2], "b": "é"}, path)
            self.assertEqual(load_json(path), {"a": [1, 2], "b": "é"})

    def test_missing_and_broken_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(JSONStorageError):
                load_json(Path(tmp) / "missing.json")
            broken = Path(tmp) / "broken.json"
            broken.write_text("{oops")
            with self.assertRaises(JSONStorageError):
                load_json(broken)


class CheckTests(unittest.TestCase):
    def test_checks_on_sample_resume(self):

        path = SAMPLES / "resumes" / "priya_sharma.txt"
        text = read_resume_text(path)
        checks = run_checks(
            path.name, len(text), text, parse_resume_text(text, path.name)
        )
        overall, tiers = score_checks(checks)
        self.assertTrue(0 <= overall <= 100)
        self.assertEqual(len(tiers), 4)
        self.assertTrue(
            all(
                c["status"] in ("pass", "warn", "fail", "info") for c in checks
            )
        )


class ApplicationKitTests(unittest.TestCase):
    def test_kit_uses_resume_details(self):
        text = read_resume_text(SAMPLES / "resumes" / "priya_sharma.txt")
        kit = build_application_kit(
            parse_resume_text(text), role="Developer", raw_text=text
        )
        self.assertIn("Priya Sharma", kit["resume_draft"])
        self.assertIn("DataNest", kit["resume_draft"])


class GameTests(unittest.TestCase):
    def test_levels_and_html(self):

        levels = skill_levels(
            "Python python PYTHON dev. Used SQL once.", ["python", "sql"]
        )
        self.assertEqual(levels["python"]["level"], "Proficient")
        self.assertEqual(levels["sql"]["level"], "Novice")
        html = build_game_html("Priya <b>", levels)
        self.assertIn("Python", html)
        self.assertNotIn("<b>", html)


if __name__ == "__main__":
    unittest.main()
