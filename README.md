# Intelligent Resume Analyzer

A Python tool that reads resumes, compares each one with a job description,
gives a **match score from 0 to 100**, and writes a simple report with a hiring
recommendation. It uses only Python's standard library (PDF reading is optional).

## Web interface (optional)

```bash
pip install streamlit pypdf
streamlit run app.py
```

Opens at http://localhost:8501 - upload resumes, set the job, see scores and download reports.

## Quick start (command line)

```bash
python main.py --resumes sample_data/resumes --job sample_data/job.json
```

Results are saved in the `output/` folder:

| File | What it holds |
|------|---------------|
| `output/parsed/<name>.json` | Details pulled from each resume |
| `output/reports/<name>_report.txt` | Full report for each candidate |
| `output/summary.txt` | Ranked shortlist of all candidates |
| `output/results.json` | All scores in one JSON file |

Other ways to run it:

```bash
python main.py --resume sample_data/resumes/priya_sharma.txt --job sample_data/job.json
python main.py --load-results output/results.json      # show a saved summary again
python -m unittest discover -s tests -v                # run the tests
```

For PDF resumes install the helper first: `pip install pypdf`.
Supported files: `.txt`, `.md`, `.pdf`, `.docx`.

## What it pulls from a resume

Name, email, phone, skills (about 70 known skills, with alternate spellings such as
"sklearn" = "scikit-learn"), years of experience (from "5 years of experience" or from
job date ranges like "Jan 2019 - Present", overlaps counted once), and highest education.

## How the score works

| Part | Points | How it is calculated |
|------|-------:|----------------------|
| Required skills | 55 | share of required skills the candidate has |
| Preferred skills | 15 | share of preferred skills the candidate has |
| Experience | 20 | candidate years / years needed (maximum 100%) |
| Education | 10 | candidate's degree level vs. the level needed |

| Score | Recommendation |
|-------|----------------|
| 80+ (and at least 70% of required skills) | Strongly Recommended |
| 65 - 79 | Recommended |
| 50 - 64 | Consider (Maybe) |
| below 50 | Not Recommended |

## Writing a job file

```json
{
  "title": "Python Developer (AI)",
  "required_skills": ["python", "sql", "git"],
  "preferred_skills": ["docker", "aws"],
  "min_experience_years": 3,
  "education": "bachelor"
}
```

`education` can be `none`, `diploma`, `bachelor`, `master` or `phd`. You can also add a
`"weights"` object to change the point split (see the table above).

## Error handling

Missing files, empty files, unsupported types, broken JSON and badly written job files
all give a clear message instead of a crash. In a batch, one bad resume is skipped
and the rest are still analysed. Missing details (for example no email) show up as
"parsing notes" in the report.

## Project layout

```
main.py                  command-line tool
resume_analyzer/
  parser.py              reads files and extracts details
  matcher.py             scoring and recommendation
  report.py              report and summary text
  storage.py             safe JSON save / load
  skills_db.py           skills list and alternate spellings
  errors.py              custom error types
sample_data/             3 sample resumes + a sample job
tests/test_analyzer.py   19 unit tests
```
