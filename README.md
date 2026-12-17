<div align="center">

<a href="https://youtu.be/SebrAIG4HmQ"><img src="docs/images/banner.png" alt="Intelligent Resume Analyzer" width="100%"></a>

<br><br>

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-3F4F75?style=for-the-badge&logo=plotly&logoColor=white)
![Chroma](https://img.shields.io/badge/Chroma-vector_search-FF6446?style=for-the-badge)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)

[![CI](https://github.com/ShivamShivaay2005/Intelligent-Resume-Analyzer_HiDevs/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ShivamShivaay2005/Intelligent-Resume-Analyzer_HiDevs/actions/workflows/ci.yml)
![Types](https://img.shields.io/badge/types-mypy_strict-2A6DB2)
![Style](https://img.shields.io/badge/style-ruff-5F5AF6)

**A Python app that reads resumes, scores each candidate from 0 to 100 against a job,<br>and writes a report with a hiring recommendation.**

[**▶ Watch the demo**](https://youtu.be/SebrAIG4HmQ) &nbsp;·&nbsp;
[Features](#features) &nbsp;·&nbsp;
[Quick start](#quick-start) &nbsp;·&nbsp;
[AI assistant](#ai-assistant) &nbsp;·&nbsp;
[Scoring](#how-the-score-works) &nbsp;·&nbsp;
[Architecture](#architecture) &nbsp;·&nbsp;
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
| 🤖 **AI assistant** | Finds relevant experience by meaning and answers questions with evidence |
| 💼 **LinkedIn suggestions** | Offers headline ideas, an About draft and a profile checklist |
| 🎮 **Skill quest** | Turns the skills in a resume into a small keyboard game |
| 💻 **Command line** | Screens a whole folder of resumes with one command |

The match score uses clear, fixed rules, so every point can be explained. The AI assistant adds evidence but never changes the score. Everything runs on your own computer, except written AI answers, which are optional.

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

You need Python 3.10 or newer. Run these from the project folder.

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
<summary><b>🐳 Use Docker instead</b></summary>
<br>

```bash
docker compose up --build
```

Then open <http://localhost:8501>. The container runs without root rights, has a read-only file system and includes a health check.

To screen resumes from the command line in Docker:

```bash
docker compose run --rm resume-analyzer python main.py --resumes sample_data/resumes --job sample_data/job.json --out /tmp/output
```

</details>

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

# Find experience related to missing skills, and ask a question
python main.py --resumes sample_data/resumes --job sample_data/job.json --related --ask "Who has put machine learning models into use?"

# Show detailed log messages
python main.py --resumes sample_data/resumes --job sample_data/job.json --verbose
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
| `module 'streamlit' has no attribute ...` | Run `python -m pip install --upgrade -r requirements.txt` |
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

## AI assistant

A resume that says "trained classifiers that predict which customers leave" never mentions machine learning. Word matching misses it. The AI assistant searches by meaning instead.

```mermaid
flowchart LR
    A[Resume] --> B[Split into<br>short passages]
    B --> C[Embeddings<br>all-MiniLM-L6-v2]
    C --> D[(Chroma<br>vector store)]
    Q[Question or<br>missing skill] --> E[Embedding]
    E --> D
    D --> F[Closest passages]
    F --> G[Evidence<br>for the recruiter]
    F -. optional .-> H[Names and contact<br>details removed]
    H -.-> I[Groq writes an<br>answer with sources]
```

- **Related experience.** For each skill marked as missing, it looks for a passage that is close in meaning.
- **Questions.** Ask about all candidates and see the passages that answer the question.
- **Written answers (optional).** With a Groq key, a language model writes a short answer that cites the passages.

In the web app, analyze candidates in **Recruiter mode**, then open **AI assistant**. The first use downloads the model (about 80 MB). After that, search works offline.

### Measured quality

`python -m evaluation.run` compares it with word matching on 16 labelled questions and 23 passages:

| Method | Right passage first | Right passage in top 3 |
|--------|--------------------:|-----------------------:|
| Word matching | 12% | 19% |
| **Search by meaning** | **56%** | **81%** |

This is a small test set written for this project, so treat the numbers as a guide. The pipeline runs it on every push and fails if quality drops.

### Privacy and safety

- Embeddings and search run on your computer, and passages are kept only in memory.
- Text goes to Groq only when you add a key **and** ask for a written answer.
- Names found by the app, emails, phone numbers and links are removed first. Other details in a passage, such as employers, are still sent.
- The model is told to ignore instructions hidden in resumes, to avoid guessing personal traits, and not to make the hiring decision.

<details>
<summary><b>Set up written answers with Groq</b></summary>
<br>

1. Create a key at <https://console.groq.com/keys>.
2. Set it in your terminal. In Windows PowerShell: `$env:GROQ_API_KEY = "your-key"`. In Linux or macOS: `export GROQ_API_KEY="your-key"`.
3. Start the app from the same terminal.

With Docker, copy `.env.example` to `.env` and add the key there. Never upload your key to GitHub.

The default model is `openai/gpt-oss-120b`. To use another one, set `GROQ_MODEL`.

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

## Architecture

Each step is a small class with one job. The web app and the command line share the same screening service.

```mermaid
flowchart TD
    Web[Web app<br>WebApp] --> Service[ScreeningService]
    CLI[Command line<br>CommandLineApp] --> Service
    Service --> Parser[ResumeParser]
    Service --> Matcher[ResumeMatcher]
    Service --> Reporter[ReportBuilder]
    Parser --> Reader[ResumeReader<br>PDF, DOCX and text readers]
    Parser --> Extractors[Contact, skill, experience<br>and education extractors]
    Matcher --> Rules[Four ScoringRule classes]
    CLI --> Storage[ResultsRepository]
    Web --> AI[RecruiterAssistant and<br>SemanticMatcher]
    CLI --> AI
    AI --> Index[ResumeIndex]
    Index --> Embedder[MiniLmEmbedder]
    Index --> Store[ChromaStore]
```

- **Typed models.** `Resume`, `Job` and `MatchResult` are read-only dataclasses, so data cannot change by accident.
- **Easy to extend.** To add a file type, write a new `TextReader`. The same pattern applies to `ScoringRule`, `CheckGroup`, `KitExporter`, `Embedder`, `VectorStore` and `LanguageModel`.
- **Easy to test.** Each class receives the parts it needs, so a test can replace any of them.
- **Static typing.** Every function has type hints, checked by `mypy` in strict mode.

## Quality checks

```bash
python -m pip install -r requirements-dev.txt
python -m pytest --cov     # tests and coverage
python -m evaluation.run   # AI search quality
mypy                       # static types
ruff check .               # style and common mistakes
ruff format --check .      # formatting
```

The suite has 147 tests, and the build fails if coverage drops below 90%. The tests also drive the real web app.

Every push runs these steps in [GitHub Actions](https://github.com/ShivamShivaay2005/Intelligent-Resume-Analyzer_HiDevs/actions):

| Step | What it checks |
|------|----------------|
| Style and types | `ruff` and `mypy --strict` |
| Tests | Python 3.10, 3.12 and 3.13 on Linux, and 3.13 on Windows |
| AI search quality | Runs the real embedding model and the labelled questions |
| Docker image | Builds and starts the container, then screens the sample resumes inside it |
| Release | Pushing a tag such as `v2.0.0` tests the code and publishes the Docker image |

To run the same checks before each commit, use `pre-commit install`.

## Project layout

<details>
<summary><b>Show all files</b></summary>

```text
app.py                   starts the web app
main.py                  starts the command-line tool
resume_analyzer/
  models.py              typed data: Resume, Job, MatchResult
  readers.py             PDF, DOCX and text readers
  sections.py            splits a resume into sections
  extractors/            contact, skills, experience and education
  parser.py              combines the reader and extractors
  matcher.py             scoring rules and recommendation
  report.py              report and shortlist text
  service.py             the screening workflow
  storage.py             safe saving and loading
  cli.py                 command-line options
  checks.py              15 resume quality checks
  application_kit.py     resume and cover letter drafts
  exporters.py           TXT, DOCX and PDF downloads
  linkedin.py            LinkedIn suggestions
  game.py                skill game
  charts.py              charts
  ai/                    passages, embeddings, vector store and assistant
  skills_db.py           skills list and other spellings
  errors.py              custom error types
  web/                   one file for each part of the web app
  assets/                style sheets and the game page
tests/                   automated tests
evaluation/              labelled questions that measure AI search
.github/workflows/       CI and release pipelines
Dockerfile               container image
docker-compose.yml       runs the container with safe settings
pyproject.toml           packages and tool settings
demo/, docs/images/      demo video and README pictures
sample_data/             3 sample resumes and a sample job
```

</details>

## Known limits

> [!NOTE]
> The score supports a recruiter's decision. It should not replace reading the resume.

- Scanned (image-only) PDFs have no text to read, so they are reported as empty.
- An unusual layout can still be misread. Check the parsing notes before deciding.
- "No experience with Python" still counts Python as a skill.
- AI search can show a passage that only looks related, so read it before relying on it.

---

<div align="center">

**Built with Python, Streamlit, Chroma, MiniLM, pypdf and Plotly**

[▶ Watch the demo](https://youtu.be/SebrAIG4HmQ) &nbsp;·&nbsp; [Back to top](#readme)

</div>
