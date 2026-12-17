<div align="center">

<a href="https://youtu.be/SebrAIG4HmQ"><img src="docs/images/banner.png" alt="Intelligent Resume Analyzer" width="100%"></a>

<br><br>

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-3F4F75?style=for-the-badge&logo=plotly&logoColor=white)
![Tests](https://img.shields.io/badge/tests-37_passing-10B981?style=for-the-badge)
![Style](https://img.shields.io/badge/style-PEP_8-5F5AF6?style=for-the-badge)

**A Python app that reads resumes, scores each candidate from 0 to 100 against a job,<br>and writes a report with a hiring recommendation.**

[**▶ Watch the demo**](https://youtu.be/SebrAIG4HmQ) &nbsp;·&nbsp;
[Features](#features) &nbsp;·&nbsp;
[Quick start](#quick-start) &nbsp;·&nbsp;
[Scoring](#how-the-score-works) &nbsp;·&nbsp;
[Project layout](#project-layout)

</div>

---

## Demo video

<div align="center">

[![Watch the demo video on YouTube](demo/preview.jpg)](https://youtu.be/SebrAIG4HmQ)

**Click the picture to watch the 2-minute demo on YouTube.** It has captions and no sound.

</div>

## Features

| Tool | What it does |
|------|--------------|
| 👥 **Recruiter mode** | Scores several resumes together and ranks the candidates |
| 📋 **Resume checker** | Runs 15 quality checks and gives a fix list |
| ✍️ **Application kit** | Creates editable resume and cover letter drafts as TXT, DOCX or PDF |
| 💼 **LinkedIn suggestions** | Offers headline ideas, an About draft and a profile checklist |
| 🎮 **Skill quest** | Turns the skills in a resume into a small keyboard game |
| 💻 **Command line** | Screens a whole folder of resumes with one command |

It runs on your own computer and uses clear, fixed rules. It does not use an AI model.

### Take a look inside

**Click a heading to open it.**

<details open>
<summary><b>👥 Recruiter mode: ranked candidates</b></summary>
<br>

Set the job requirements, upload the resumes, and see everyone ranked by score.

<img src="docs/images/leaderboard.jpg" alt="Candidates ranked by match score" width="100%">

</details>

<details>
<summary><b>🔍 Full analysis: why a candidate got that score</b></summary>
<br>

Matched skills are green and missing skills are red.

<img src="docs/images/analysis.jpg" alt="Points and skills for one candidate" width="100%">

</details>

<details>
<summary><b>📊 Comparison chart: where the points come from</b></summary>
<br>

<img src="docs/images/chart.jpg" alt="Chart comparing the points of three candidates" width="100%">

</details>

<details>
<summary><b>📋 Resume checker: score, checks and fix list</b></summary>
<br>

<img src="docs/images/checker.jpg" alt="Resume score and quality checks" width="100%">
<img src="docs/images/fix-list.jpg" alt="Score map, job keywords and fix list" width="100%">

</details>

<details>
<summary><b>✍️ Application kit: drafts you can edit</b></summary>
<br>

Brackets mark the details you need to add yourself.

<img src="docs/images/application-kit.jpg" alt="Editable cover letter draft and downloads" width="100%">

</details>

<details>
<summary><b>🎮 Skill quest: collect the skill coins</b></summary>
<br>

<div align="center"><img src="docs/images/skill-quest.gif" alt="The skill game being played" width="480"></div>

</details>

## Quick start

Run these from the project folder.

**1. Install the packages**

```bash
python -m pip install -r requirements.txt
```

**2. Start the web app**

```bash
python -m streamlit run app.py
```

**3. Open <http://localhost:8501>** and choose **Recruiter mode**. Tick the 3 sample resumes to try it straight away.

<details>
<summary><b>💻 Use the command line instead</b></summary>
<br>

```bash
# Screen a whole folder
python main.py --resumes sample_data/resumes --job sample_data/job.json

# Screen one resume
python main.py --resume sample_data/resumes/priya_sharma.txt --job sample_data/job.json

# Show a saved summary again
python main.py --load-results output/results.json
```

Results are saved in the `output/` folder:

| File | What it holds |
|------|---------------|
| `output/parsed/<name>.json` | Details pulled from each resume |
| `output/reports/<name>_report.txt` | Full report for each candidate |
| `output/summary.txt` | Ranked shortlist of all candidates |
| `output/results.json` | All scores in one JSON file |

</details>

<details>
<summary><b>🛠️ Fix common problems</b></summary>
<br>

| Message | What to do |
|---------|------------|
| `streamlit is not recognized` | Use `python -m streamlit run app.py` |
| `No such file: requirements.txt` | Move into the folder that contains `app.py`, then try again |
| `Reading PDF files needs the 'pypdf' package` | Run `python -m pip install pypdf` |

</details>

## How it works

```mermaid
flowchart LR
    A[Resume<br>PDF, DOCX, TXT, MD] --> B[Read text]
    B --> C[Extract details]
    C --> E[Compare and score]
    D[Job requirements] --> E
    E --> F[Report]
    E --> G[Ranked shortlist]
    E --> H[JSON results]
```

<details>
<summary><b>What it pulls from a resume</b></summary>
<br>

- **Name, email and phone.** Job titles, places and headings near the top are skipped.
- **Skills.** It knows 145 skills, with other spellings such as "sklearn" = "scikit-learn". Every skill named in the job is also searched for. Everyday words such as "rest" and "excel" only count when used as a skill.
- **Years of experience.** Taken from "5 years of experience" or from job dates, whichever is higher. Dates can look like `Jan 2019 - Present`, `03/2021 - 05/2023`, `Jan '21` or `2021`. Overlaps are counted once and future months are ignored.
- **Highest education.** Diploma, bachelor, master or PhD, including B.Des, BBA, B.A., BS and MS.

</details>

## How the score works

| Part | Points | How it is calculated |
|------|-------:|----------------------|
| Required skills | **55** | Share of required skills the candidate has |
| Preferred skills | **15** | Share of preferred skills the candidate has |
| Experience | **20** | Candidate's years divided by years needed, up to 100% |
| Education | **10** | Candidate's degree level compared with the level needed |

| Score | Recommendation |
|-------|----------------|
| 80 or more, with at least 70% of required skills | 🟢 Strongly Recommended |
| 65 and above | 🔵 Recommended |
| 50 to below 65 | 🟠 Consider (Maybe) |
| Below 50 | 🔴 Not Recommended |

**Results for the sample resumes**

| Candidate | Score | Recommendation |
|-----------|------:|----------------|
| Priya Sharma | **100** | 🟢 Strongly Recommended |
| Rahul Verma | **52** | 🟠 Consider (Maybe) |
| Amit Kumar | **5** | 🔴 Not Recommended |

<details>
<summary><b>Write your own job file</b></summary>
<br>

```json
{
  "title": "Python Developer (AI)",
  "required_skills": ["python", "sql", "git"],
  "preferred_skills": ["docker", "aws"],
  "min_experience_years": 3,
  "education": "bachelor"
}
```

`education` can be `none`, `diploma`, `bachelor`, `master` or `phd`.

To change the point split, add `"weights"`, for example `"weights": {"required_skills": 60, "experience": 15}`. Weights cannot be negative, and the score always stays between 0 and 100.

</details>

## Error handling

- Missing, empty, damaged or unsupported files give a clear message instead of a crash.
- Broken JSON and badly written job files are explained in the same way.
- One bad resume is skipped, and the rest are still scored.
- Candidates with the same name get separate files.
- Missing details, such as no email, appear as "parsing notes" in the report.

## Tests

```bash
python -m unittest discover -s tests -t . -v
```

All 37 tests pass. They cover parsing, scoring, file handling and the command line.

## Project layout

<details>
<summary><b>Show all files</b></summary>

```text
main.py                  command-line tool
app.py                   web app
resume_analyzer/
  parser.py              reads files and extracts details
  matcher.py             checks the job, scoring and recommendation
  report.py              report and summary text
  storage.py             safe saving and loading
  skills_db.py           skills list and other spellings
  errors.py              custom error types
  checks.py              15 resume quality checks (web)
  charts.py              charts (web)
  application_kit.py     drafts and TXT/DOCX/PDF exports (web)
  linkedin.py            LinkedIn suggestions (web)
  game.py                skill game (web)
  assets/                style sheets and the game page
demo/                    demo video and its preview picture
docs/images/             pictures used in this README
sample_data/             3 sample resumes and a sample job
tests/test_analyzer.py   37 unit tests
```

</details>

## Known limits

> [!NOTE]
> The score supports a recruiter's decision. It should not replace reading the resume.

- Scanned (image-only) PDFs have no text to read, so they are reported as empty.
- An unusual layout can still be misread. Check the parsing notes before deciding.
- "No experience with Python" still counts Python as a skill.

---

<div align="center">

**Built with Python, Streamlit, pypdf and Plotly**

[▶ Watch the demo](https://youtu.be/SebrAIG4HmQ) &nbsp;·&nbsp; [Back to top](#readme)

</div>
