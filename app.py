"""Streamlit web interface for the Intelligent Resume Analyzer.

Run with:  streamlit run app.py
"""

import json
import tempfile
from html import escape
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from resume_analyzer import charts
from resume_analyzer.application_kit import (
    application_kit_docx,
    application_kit_pdf,
    application_kit_text,
    build_application_kit,
)
from resume_analyzer.charts import (
    candidate_bars,
    keyword_donut,
    radar,
    status_donut,
)
from resume_analyzer.game import LEVELS, build_game_html, skill_levels
from resume_analyzer.linkedin import linkedin_suggestions
from resume_analyzer.errors import ResumeAnalyzerError
from resume_analyzer.matcher import job_skills, match_resume, validate_job
from resume_analyzer.checks import CATEGORIES, run_checks, score_checks
from resume_analyzer.parser import (
    extract_skills,
    parse_resume_file,
    parse_resume_text,
    read_resume_text,
)
from resume_analyzer.report import build_report, build_summary

SAMPLES = Path(__file__).parent / "sample_data" / "resumes"
ASSETS = Path(__file__).parent / "resume_analyzer" / "assets"
COLORS = {
    "Strongly Recommended": "#10b981",
    "Recommended": "#38bdf8",
    "Consider (Maybe)": "#f59e0b",
    "Not Recommended": "#f43f5e",
}
LABELS = {
    "required_skills": "Required skills",
    "preferred_skills": "Preferred skills",
    "experience": "Experience",
    "education": "Education",
}


def load_css(filename):
    """Add one of the style sheets to the page."""
    css = (ASSETS / filename).read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def pills(items, css_class):
    """Return skill tags as HTML."""
    if not items:
        return '<span class="meta">None</span>'
    return "".join(
        f'<span class="pill {css_class}">{escape(i)}</span>' for i in items
    )


def split(text):
    """Turn comma-separated text into a clean list."""
    return [s.strip() for s in text.split(",") if s.strip()]


def run_analysis(files, job):
    """Parse and score uploads; return (ranked results, failures)."""
    results, failures = [], []
    with tempfile.TemporaryDirectory() as tmp:
        for name, data in files:
            path = Path(tmp) / Path(name).name
            path.write_bytes(data)
            try:
                resume = parse_resume_file(path, job_skills(job))
                result = match_resume(resume, job)
                result["report"] = build_report(resume, result)
                result["parsed"] = resume
                results.append(result)
            except ResumeAnalyzerError as error:
                failures.append((name, str(error)))
    return sorted(results, key=lambda r: r["score"], reverse=True), failures


def show_card(rank, r):
    """Show one ranked candidate with the full analysis below."""
    color = COLORS[r["recommendation"]]
    score, badge = r["score"], r["recommendation"]
    name = escape(str(r["candidate"]))
    email = escape(r["email"] or "No email found")
    ring = f"conic-gradient({color} {score}%, #e5e7eb 0)"
    st.markdown(
        f'<div class="card"><div class="rank">#{rank}</div>'
        f'<div class="ring" style="background:{ring}">'
        f"<span>{score:.0f}</span></div>"
        '<div><div style="font-size:1.15rem;font-weight:600">'
        f'{name}</div><div class="meta">{email} &nbsp;|&nbsp; '
        f'{r["candidate_experience_years"]} yrs exp</div>'
        f'<span class="badge" style="background:{color}26;color:{color}">'
        f"{badge}</span></div></div>",
        unsafe_allow_html=True,
    )
    with st.expander("View full analysis"):
        for key, label in LABELS.items():
            part = r["breakdown"][key]
            st.caption(
                f"{label}: {part['percent']}% match"
                f" ({part['points']}/{part['weight']} pts)"
            )
            st.progress(min(int(part["percent"]), 100))
        st.markdown(
            "**Required skills**<br>"
            + pills(r["matched_required"], "ok")
            + pills(r["missing_required"], "miss"),
            unsafe_allow_html=True,
        )
        st.markdown(
            "**Preferred skills**<br>"
            + pills(r["matched_preferred"], "ok")
            + pills(r["missing_preferred"], "miss"),
            unsafe_allow_html=True,
        )
        for warning in r["parsed"]["warnings"]:
            st.warning(warning)
        st.download_button(
            "Download report (.txt)",
            r["report"],
            file_name=f"{rank}_{r['candidate']}_report.txt".replace(" ", "_"),
            key=f"dl_{rank}",
        )


def recruiter_view():
    """Recruiter mode: job form, uploads, ranking and downloads."""
    with st.expander("Job requirements", expanded=True):
        title = st.text_input("Job title", "Python Developer (AI)")
        required = st.text_area(
            "Required skills (comma separated)",
            "python, sql, git, rest api, machine learning",
        )
        preferred = st.text_area(
            "Preferred skills", "docker, langchain, aws, fastapi"
        )
        years = st.number_input(
            "Minimum experience (years)", 0.0, 30.0, 3.0, 0.5
        )
        education = st.selectbox(
            "Minimum education",
            ["none", "diploma", "bachelor", "master", "phd"],
            index=2,
        )

    uploads = st.file_uploader(
        "Upload resumes (PDF, DOCX, TXT)",
        type=["pdf", "docx", "txt", "md"],
        accept_multiple_files=True,
    )
    use_samples = st.checkbox("Or try with the 3 sample resumes")

    if st.button("Analyze candidates", type="primary", width="stretch"):
        files = [(u.name, u.getvalue()) for u in uploads]
        if use_samples and SAMPLES.is_dir():
            files += [
                (p.name, p.read_bytes()) for p in sorted(SAMPLES.glob("*.txt"))
            ]
        try:
            job = validate_job(
                {
                    "title": title,
                    "required_skills": split(required),
                    "preferred_skills": split(preferred),
                    "min_experience_years": years,
                    "education": education,
                }
            )
        except ResumeAnalyzerError as error:
            st.error(str(error))
            return
        if not files:
            st.info(
                "Please upload at least one resume or tick the sample option."
            )
            return
        with st.spinner("Reading resumes and scoring candidates..."):
            st.session_state["data"] = (job, *run_analysis(files, job))

    if "data" not in st.session_state:
        return
    job, results, failures = st.session_state["data"]
    for name, error in failures:
        st.error(f"{name}: {error}")
    if not results:
        return

    scores = [r["score"] for r in results]
    cols = st.columns(4)
    stats = [
        (len(results), "Candidates"),
        (max(scores), "Top score"),
        (round(sum(scores) / len(scores), 1), "Average score"),
        (sum(s >= 65 for s in scores), "Shortlisted (65+)"),
    ]
    for col, (value, label) in zip(cols, stats):
        col.markdown(
            f'<div class="stat"><b>{value}</b><small>{label}</small></div>',
            unsafe_allow_html=True,
        )

    st.subheader("Leaderboard")
    for rank, result in enumerate(results, 1):
        show_card(rank, result)

    st.plotly_chart(candidate_bars(results), width="stretch")

    clean = [
        {k: v for k, v in r.items() if k not in ("report", "parsed")}
        for r in results
    ]
    left, right = st.columns(2)
    left.download_button(
        "Download results (.json)",
        json.dumps({"job": job["title"], "results": clean}, indent=2),
        file_name="results.json",
        width="stretch",
    )
    right.download_button(
        "Download shortlist summary (.txt)",
        build_summary(clean, job["title"]),
        file_name="summary.txt",
        width="stretch",
    )


ICONS = {"pass": "✅", "warn": "⚠️", "fail": "❌", "info": "ℹ️"}
FEATURES = {
    "ATS essentials": (
        "File format and size, professional email, profile links, "
        "file name and resume length."
    ),
    "Resume sections": (
        "Essential sections, contact information and section order."
    ),
    "Content": (
        "Parse rate, quantified impact, action verbs, bullet length "
        "and repeated words."
    ),
    "Job tailoring": (
        "Hard skills match, soft skills and missing keywords "
        "from the job post."
    ),
}
FAQ = [
    (
        "What is an ATS?",
        (
            "An Applicant Tracking System stores and searches resumes before a"
            " recruiter reads them. If it cannot read your resume, you may"
            " never be seen."
        ),
    ),
    (
        "How is the score made?",
        (
            "Every check gives full, half or zero points. The score is the "
            "average of all checks, so each fix you make raises it."
        ),
    ),
    (
        "What is a good score?",
        (
            "80 or more means the resume is mostly ready. Still read it "
            "once yourself before applying."
        ),
    ),
    (
        "Is my data safe?",
        (
            "Yes. The checker runs on your own computer. Nothing is uploaded "
            "or shared."
        ),
    ),
]


def ring_html(score):
    """Return the circular score display as HTML."""
    return (
        f'<div class="aring" style="--p:{score};--c:{score_color(score)}"><div'
        ' class="aring-in"><span class="count"'
        f' style="--t:{score}"></span><small>out of 100</small></div></div>'
    )


def score_color(score):
    """Pick a colour for a score."""
    return (
        "#10b981" if score >= 80 else "#f59e0b" if score >= 60 else "#f43f5e"
    )


def landing_sections():
    """Show the feature list and FAQ before a resume is added."""
    st.markdown("### What we check")
    for col, (cat, items) in zip(st.columns(4), FEATURES.items()):
        col.markdown(
            f'<div class="feature"><h4>{cat}</h4><p'
            f' class="meta">{items}</p></div>',
            unsafe_allow_html=True,
        )
    st.markdown("### How your score is made")
    one, two = st.columns(2)
    one.markdown(
        '<div class="feature"><h4>1. Can a machine read it?</h4><p'
        ' class="meta">We read your resume like an ATS and see how much we'
        " understand: name, contact, skills, education and"
        " sections.</p></div>",
        unsafe_allow_html=True,
    )
    two.markdown(
        '<div class="feature"><h4>2. Will a recruiter like it?</h4><p'
        ' class="meta">We look for numbers, strong action verbs, clear bullets'
        " and keywords from the job you want.</p></div>",
        unsafe_allow_html=True,
    )
    st.markdown("### Frequently asked questions")
    for question, answer in FAQ:
        with st.expander(question):
            st.write(answer)


def linkedin_section(parsed):
    """Show LinkedIn profile suggestions."""
    tips = linkedin_suggestions(parsed)
    st.subheader("LinkedIn boost")
    st.caption(
        "Drafts use only skills found in your resume. Fill the [brackets]"
        " yourself and keep everything true."
    )
    headline, about, todo = st.tabs(
        ["Headline ideas", "About section", "Profile checklist"]
    )
    with headline:
        for text in tips["headlines"]:
            st.code(text, language=None)
    with about:
        st.code(tips["about"], language=None)
        st.markdown(
            "**Skills to pin:** " + pills(tips["skills"], "ok"),
            unsafe_allow_html=True,
        )
        st.write(" ".join(tips["hashtags"]))
    with todo:
        for i, item in enumerate(tips["checklist"]):
            st.checkbox(item, key=f"li_{i}")


def application_kit_section(
    parsed, resume_text, match, role, company, career_stage, job_description
):
    """Show the editable application kit and its downloads."""
    st.markdown(
        '<div class="section-heading"><div><span class="eyebrow">NEXT STEP /'
        " APPLICATION KIT</span><h2>Tailor your materials for this"
        " role</h2><p>Get a resume summary starter, keyword priorities, and a"
        ' cover letter draft.</p></div><span class="section-note">LOCAL DRAFTS'
        " · EDIT BEFORE USING</span></div>",
        unsafe_allow_html=True,
    )
    st.caption(
        "Drafts use only details found in your resume and leave placeholders"
        " for anything that needs your input. No external AI service is used."
    )
    kit = build_application_kit(
        parsed, role, company, career_stage, match, resume_text
    )
    signature = json.dumps(
        {
            "file": parsed.get("file"),
            "resume_text": resume_text,
            "skills": parsed.get("skills", []),
            "experience": parsed.get("experience_years", 0),
            "role": role,
            "company": company,
            "career_stage": career_stage,
            "job_description": job_description,
            "matched": (
                match["matched_required"] + match["matched_preferred"]
                if match
                else []
            ),
            "missing": (
                match["missing_required"] + match["missing_preferred"]
                if match
                else []
            ),
        },
        sort_keys=True,
    )
    if st.session_state.get("application_kit_signature") != signature:
        st.session_state["application_kit_signature"] = signature
        st.session_state["application_resume_edit"] = kit["resume_draft"]
        st.session_state["application_summary_edit"] = kit["summary"]
        st.session_state["application_summary_synced"] = kit["summary"]
        st.session_state["application_letter_edit"] = kit["letter"]

    if kit["coverage"] is not None:
        st.metric("Recognized job-skill coverage", f"{kit['coverage']}%")
        st.caption(
            "This compares known skills found in your resume with known skills"
            " found in the job description. It is not a hiring prediction."
        )
        st.markdown(
            "**Matched skills**<br>" + pills(kit["matched"], "ok"),
            unsafe_allow_html=True,
        )
        if kit["missing"]:
            st.markdown(
                "**Not found in the resume**<br>"
                + pills(kit["missing"], "miss"),
                unsafe_allow_html=True,
            )
    elif job_description.strip():
        st.info(
            "No recognized skills were found in the job description. Review"
            " its requirements manually and use the drafts as a starting"
            " point."
        )
    st.info(kit["section_order"])

    summary = st.text_area(
        "Editable resume summary starter",
        key="application_summary_edit",
        height=110,
    )
    previous_summary = st.session_state.get(
        "application_summary_synced", kit["summary"]
    )
    if summary != previous_summary:
        draft = st.session_state.get(
            "application_resume_edit", kit["resume_draft"]
        )
        if previous_summary in draft:
            st.session_state["application_resume_edit"] = draft.replace(
                previous_summary, summary, 1
            )
        st.session_state["application_summary_synced"] = summary
    resume_draft = st.text_area(
        "Editable ATS-friendly resume draft",
        key="application_resume_edit",
        height=360,
    )
    st.download_button(
        "Download resume draft (.txt)",
        resume_draft,
        file_name="tailored_resume_draft.txt",
        width="stretch",
    )
    letter = st.text_area(
        "Editable cover letter starter",
        key="application_letter_edit",
        height=240,
    )
    st.markdown("**Achievement bullet framework**")
    st.code(kit["bullet_template"], language=None)
    with st.expander("Interview preparation prompts"):
        for prompt in kit["interview_prompts"]:
            st.markdown(f"- {prompt}")
    st.markdown("**Download the full application kit**")
    txt_col, docx_col, pdf_col = st.columns(3)
    txt_col.download_button(
        "Full kit · TXT",
        application_kit_text(kit, summary, letter, resume_draft),
        file_name="application_kit.txt",
        width="stretch",
    )
    docx_col.download_button(
        "Full kit · DOCX",
        application_kit_docx(kit, summary, letter, resume_draft),
        file_name="application_kit.docx",
        mime=(
            "application/vnd.openxmlformats-officedocument"
            ".wordprocessingml.document"
        ),
        width="stretch",
    )
    pdf_col.download_button(
        "Full kit · PDF",
        application_kit_pdf(kit, summary, letter, resume_draft),
        file_name="application_kit.pdf",
        mime="application/pdf",
        width="stretch",
    )


def checker_view():
    """Resume checker: health checks, fix list and extras."""
    left, right = st.columns([3, 2])
    upload = left.file_uploader(
        "Drop your resume here - PDF, DOCX or TXT (max 2 MB)",
        type=["pdf", "docx", "txt"],
        key="check_upload",
    )
    sample_preview = left.checkbox(
        "Preview with the built-in student resume", key="check_sample_preview"
    )
    target_role = right.text_input(
        "Target role (optional)", placeholder="e.g. Junior Data Analyst"
    )
    company = right.text_input(
        "Company (optional)", placeholder="Company name"
    )
    career_stage = right.selectbox(
        "Career stage", ["Student / early-career", "Experienced professional"]
    )
    jd = right.text_area(
        "Paste a job description (optional)",
        height=130,
        placeholder="Add the role requirements to find keyword gaps...",
    )
    st.caption(
        "🔒 Everything runs on your own computer. Nothing is uploaded or"
        " shared."
    )
    if not upload and not sample_preview:
        landing_sections()
        return
    try:
        if sample_preview:
            sample_path = SAMPLES / "priya_sharma.txt"
            text = read_resume_text(sample_path)
            source_name = sample_path.name
            source_size = sample_path.stat().st_size
        else:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / Path(upload.name).name
                path.write_bytes(upload.getvalue())
                text = read_resume_text(path)
            source_name = upload.name
            source_size = upload.size
        parsed = parse_resume_text(text, source_name)
    except ResumeAnalyzerError as error:
        st.error(str(error))
        return

    st.session_state["resume"] = (text, parsed)
    match = None
    wanted = extract_skills(jd) if jd.strip() else []
    if wanted:
        match = match_resume(
            parsed,
            validate_job(
                {
                    "title": target_role or "Target role",
                    "required_skills": wanted,
                }
            ),
        )
    checks = run_checks(source_name, source_size, text, parsed, match)
    overall, tiers = score_checks(checks)
    verdict = (
        "Strong - mostly ready to send."
        if overall >= 80
        else (
            "Good start - fix the items on the right."
            if overall >= 60
            else "Needs work - start with the red items."
        )
    )

    if overall >= 85 and st.session_state.get("party") != source_name:
        st.balloons()
        st.session_state["party"] = source_name

    side, main_col = st.columns([1, 2])
    with side:
        st.markdown(ring_html(overall), unsafe_allow_html=True)
        st.markdown(f"#### Resume score\n{verdict}")
        for cat in CATEGORIES:
            st.caption(f"{cat}: {'n/a' if tiers[cat] is None else tiers[cat]}")
            st.progress(tiers[cat] or 0)
        if match:
            st.markdown(
                "**Job keywords**<br>"
                + pills(match["matched_required"], "ok")
                + pills(match["missing_required"], "miss"),
                unsafe_allow_html=True,
            )
    with main_col:
        for cat in CATEGORIES:
            with st.expander(
                f"{cat} - {'n/a' if tiers[cat] is None else tiers[cat]}",
                expanded=True,
            ):
                for c in (c for c in checks if c["category"] == cat):
                    st.markdown(
                        f"{ICONS[c['status']]} **{c['name']}** - {c['detail']}"
                    )
                    if c["tip"] and c["status"] != "pass":
                        st.caption(f"Fix: {c['tip']}")

    chart_a, chart_b = st.columns(2)
    chart_a.plotly_chart(radar(tiers), width="stretch")
    chart_b.plotly_chart(
        (
            keyword_donut(match["matched_required"], match["missing_required"])
            if match
            else status_donut(checks)
        ),
        width="stretch",
    )

    todo = sorted(
        (c for c in checks if c["status"] in ("fail", "warn") and c["tip"]),
        key=lambda c: c["status"] != "fail",
    )
    st.subheader("Your fix list")
    if not todo:
        st.success("Nothing to fix - great resume!")
    for i, c in enumerate(todo):
        st.checkbox(f"{c['name']}: {c['tip']}", key=f"todo_{i}")
    report = "\n".join(
        f"[{c['status'].upper()}] {c['name']}: {c['detail']} {c['tip']}"
        for c in checks
    )
    st.download_button(
        "Download checklist (.txt)",
        f"Resume score: {overall}/100\n\n{report}",
        file_name="resume_checklist.txt",
    )
    application_kit_section(
        parsed, text, match, target_role, company, career_stage, jd
    )
    linkedin_section(parsed)


def quest_view():
    """Show the skill game and the skill levels behind it."""
    load_css("pixel.css")
    data = st.session_state.get("resume")
    sample = st.checkbox(
        "Play with a sample resume instead", value=data is None
    )
    if sample:
        path = SAMPLES / "priya_sharma.txt"
        try:
            text = read_resume_text(path)
        except ResumeAnalyzerError as error:
            st.error(str(error))
            return
        parsed = parse_resume_text(text, path.name)
    else:
        text, parsed = data

    guide_col, _ = st.columns([1.25, 4])
    with guide_col:
        if st.button("★ Skill level guide", key="quest_skill_guide"):
            st.session_state["quest_guide_open"] = not st.session_state.get(
                "quest_guide_open", False
            )
    if st.session_state.get("quest_guide_open"):
        st.markdown(
            '<div class="guide-panel"><b>Skill mentions in the resume</b><br>'
            "★ Novice: 0–1 · ★★ Competent: 2 · ★★★ Proficient: 3–4 · "
            "★★★★ Expert: 5+</div>",
            unsafe_allow_html=True,
        )

    levels = skill_levels(text, parsed["skills"])
    game = build_game_html(
        parsed["name"], levels, contact=parsed.get("email", "")
    )
    if hasattr(st, "iframe"):
        st.iframe(game, height=560)
    else:
        components.html(game, height=560)

    st.markdown(
        '<div class="px"><div class="px-title"><small>STAGE 01 / SKILL'
        f' MAP</small>{escape(parsed["name"] or "PLAYER")} · SKILL'
        " LOADOUT</div></div>",
        unsafe_allow_html=True,
    )
    legend = "".join(
        f'<span class="px-chip">{n}<b>{"★" * s}{"☆" * (4 - s)}</b></span>'
        for _, n, s in reversed(LEVELS)
    )
    st.markdown(f'<div class="px">{legend}</div>', unsafe_allow_html=True)
    st.caption(
        "Skill levels reflect mentions in the resume. They are not a skill"
        " test."
    )
    ordered = sorted(levels.items(), key=lambda kv: -kv[1]["count"])
    chips = "".join(
        f'<span class="px-chip">{escape(skill.upper())}'
        f'<b>{"★" * v["stars"]}{"☆" * (4 - v["stars"])}</b>{v["level"]}</span>'
        for skill, v in ordered
    )
    st.markdown(f'<div class="px">{chips}</div>', unsafe_allow_html=True)
    mail = f"mailto:{parsed['email']}" if parsed.get("email") else "#"
    st.markdown(
        f'<div class="px"><a class="px-btn" href="{mail}">HIRE THIS'
        " PLAYER</a></div>",
        unsafe_allow_html=True,
    )


def main():
    """Lay out the page header and the three tabs."""
    st.set_page_config(
        page_title="Resume Lab | Resume Analyzer",
        page_icon="📄",
        layout="wide",
    )
    charts.BASE["font"]["color"] = "#161a2b"
    load_css("product.css")
    st.markdown(
        '<div class="app-header"><div class="app-logo">R</div>'
        '<span class="app-brand">RESUME LAB</span>'
        '<span class="app-kicker">A SMARTER WAY TO PREPARE</span>'
        '<span class="local-pill"><i></i>PRIVATE BY DESIGN</span></div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<section class="product-hero"><div class="hero-copy"><div'
        ' class="hero-eyebrow">CAREER TOOLKIT · RESUME REVIEW</div><h1>A'
        " clearer path to your <span>next role.</span></h1><p>See what is"
        " working, spot the gaps, and get practical next steps before you"
        " apply. Your resume is analyzed on this device.</p><div"
        ' class="hero-tags"><span class="hero-tag">15 quality'
        ' checks</span><span class="hero-tag">Job keyword matching</span><span'
        ' class="hero-tag">Actionable feedback</span></div><div'
        ' class="hero-actions"><a class="hero-cta" href="#resume-upload">Start'
        ' my free review <span>→</span></a><span class="hero-quiet">No account'
        " needed · Runs locally</span></div></div><div"
        ' class="workflow-card"><div class="workflow-title">Your review, in'
        ' three steps</div><div class="workflow-step"><b>01</b><span>Add a'
        " resume<small>PDF, DOCX or TXT</small></span></div><div"
        ' class="workflow-step"><b>02</b><span>Review the score<small>See'
        " strengths and gaps</small></span></div><div"
        ' class="workflow-step"><b>03</b><span>Make your next move<small>Use a'
        " focused fix list</small></span></div></div></section>",
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="proof-strip"><div'
        ' class="proof-item"><b>15</b><span>resume checks</span></div><div'
        ' class="proof-item"><b>4</b><span>review categories</span></div><div'
        ' class="proof-item"><b>3</b><span>tools in one app</span></div><div'
        ' class="proof-item"><b>Local</b><span>analysis'
        " session</span></div></div>",
        unsafe_allow_html=True,
    )
    st.markdown('<div class="arcade-rule"></div>', unsafe_allow_html=True)
    check_tab, recruiter_tab, quest_tab = st.tabs(
        ["Resume checker", "Recruiter mode", "Skill quest"]
    )
    with check_tab:
        st.markdown(
            '<div id="resume-upload" class="section-heading"><div><span'
            ' class="eyebrow">01 / YOUR RESUME</span><h2>Get a clear, useful'
            " review</h2><p>Upload a resume and add a job description to find"
            ' keyword gaps.</p></div><span class="section-note">PDF · DOCX ·'
            " TXT</span></div>",
            unsafe_allow_html=True,
        )
        checker_view()
    with recruiter_tab:
        st.markdown(
            '<div class="section-heading"><div><span class="eyebrow">02 / FOR'
            " HIRING TEAMS</span><h2>Compare candidates with a consistent"
            " rubric</h2><p>Set role requirements, then review a ranked"
            " shortlist.</p></div></div>",
            unsafe_allow_html=True,
        )
        recruiter_view()
    with quest_tab:
        st.markdown(
            '<div class="section-heading"><div><span class="eyebrow">03 /'
            " INTERACTIVE FEATURE</span><h2>Explore your skill map</h2><p>Play"
            " a short keyboard-controlled quest built from resume"
            " mentions.</p></div></div>",
            unsafe_allow_html=True,
        )
        quest_view()


if __name__ == "__main__":
    main()
