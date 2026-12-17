# Intelligent Resume Analyzer

A Python tool that reads resumes, compares each one with a job description,
gives a **match score from 0 to 100**, and writes a simple report with a hiring
recommendation. The command-line tool uses only Python's standard library, plus `pypdf`
if you want to read PDF resumes. It works with clear, fixed rules and does not use an AI model.

## Web interface (optional)

```bash
pip install -r requirements.txt
streamlit run app.py
```

Opens at http://localhost:8501 - upload a resume, review the score, and download reports.
The interface also includes recruiter screening and an optional keyboard-controlled skill quest.

After a resume is analyzed, enter a target role and job description to build a local
application kit. It creates an editable ATS-friendly draft using the resume's existing
sections, a targeted summary and cover-letter starter, recognized keyword coverage,
an impact-bullet framework, and interview prompts. Export the kit as TXT, DOCX, or PDF.
Drafts include placeholders for facts that need your input; this feature does not call an AI service.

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
python -m unittest discover -s tests -t . -v           # run the tests
```

For PDF resumes install the helper first: `pip install pypdf`.
Supported files: `.txt`, `.md`, `.pdf`, `.docx`.

## What it pulls from a resume

- **Name, email and phone.** Job titles, places and headings near the top are skipped.
- **Skills.** About 140 known skills, with other spellings such as "sklearn" =
  "scikit-learn". Every skill named in the job is also searched for, even if it is not in
  the list. Everyday words such as "rest" and "excel" only count when used as a skill.
- **Years of experience.** Taken from "5 years of experience" or from job dates, whichever
  is higher. Dates can look like `Jan 2019 - Present`, `03/2021 - 05/2023`, `Jan '21` or
  `2021`. Overlaps are counted once and future months are ignored.
- **Highest education.** Diploma, bachelor, master or PhD, including B.Des, BBA, B.A., BS
  and MS.

### Known limits

- Scanned (image-only) PDFs have no text to read, so they are reported as empty.
- Names and dates are found with rules, so an unusual layout can still be misread. Check
  the "parsing notes" in the report before making a decision.
- "No experience with Python" still counts Python as a skill.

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
`"weights"` object to change the point split, for example
`"weights": {"required_skills": 60, "experience": 15}`. Weights cannot be negative, and the
final score always stays between 0 and 100.

## Error handling

Missing files, empty files, unsupported types, broken JSON and badly written job files
all give a clear message instead of a crash. In a batch, one bad resume is skipped
and the rest are still analysed. Candidates with the same name get separate files. Missing details (for example no email) show up as
"parsing notes" in the report.

## Project layout

```
main.py                  command-line tool
app.py                   web interface
resume_analyzer/
  parser.py              reads files and extracts details
  matcher.py             checks the job, scoring and recommendation
  report.py              report and summary text
  storage.py             safe saving and loading
  skills_db.py           skills list and other spellings
  errors.py              custom error types
  checks.py              15 resume health checks (web)
  charts.py              charts (web)
  application_kit.py     role-tailored drafts and TXT/DOCX/PDF exports (web)
  linkedin.py            LinkedIn suggestions (web)
  game.py                skill game (web)
  assets/                style sheets and the game page
sample_data/             3 sample resumes + a sample job
tests/test_analyzer.py   37 unit tests
```
