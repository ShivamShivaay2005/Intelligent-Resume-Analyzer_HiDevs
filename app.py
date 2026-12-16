"""Streamlit web interface for the Intelligent Resume Analyzer.

Run with:  streamlit run app.py
"""

import json
import tempfile
from html import escape
from pathlib import Path

import streamlit as st

from resume_analyzer.errors import ResumeAnalyzerError
from resume_analyzer.matcher import match_resume, validate_job
from resume_analyzer.parser import parse_resume_file
from resume_analyzer.report import build_report, build_summary

SAMPLES = Path(__file__).parent / "sample_data" / "resumes"
COLORS = {
    "Strongly Recommended": "#10b981",
    "Recommended": "#38bdf8",
    "Consider (Maybe)": "#f59e0b",
    "Not Recommended": "#f43f5e",
}
LABELS = {"required_skills": "Required skills", "preferred_skills": "Preferred skills",
          "experience": "Experience", "education": "Education"}

CSS = """
<style>
#MainMenu, footer {visibility: hidden;}
.block-container {padding-top: 2rem; max-width: 1100px;}
.hero {padding: 2.2rem 2.4rem; border-radius: 22px; margin-bottom: 1.4rem;
  background: radial-gradient(circle at 15% 20%, #4c1d95 0%, #1e1b4b 45%, #0b1020 100%);
  border: 1px solid rgba(255,255,255,.08); box-shadow: 0 20px 60px rgba(76,29,149,.35);}
.hero h1 {font-size: 2.5rem; margin: 0; letter-spacing: -.02em;
  background: linear-gradient(90deg,#fff,#c4b5fd 60%,#67e8f9);
  -webkit-background-clip: text; -webkit-text-fill-color: transparent;}
.hero p {color: #c7d2fe; margin: .5rem 0 0; font-size: 1.05rem;}
.pill {display:inline-block; padding:.2rem .7rem; margin:.15rem .25rem .15rem 0;
  border-radius:999px; font-size:.8rem; border:1px solid rgba(255,255,255,.12);}
.ok {background: rgba(16,185,129,.15); color:#6ee7b7;}
.miss {background: rgba(244,63,94,.13); color:#fda4af;}
.card {display:flex; align-items:center; gap:1.3rem; padding:1.1rem 1.4rem;
  border-radius:18px; margin:.6rem 0; background:rgba(255,255,255,.04);
  border:1px solid rgba(255,255,255,.08); transition: transform .2s, border-color .2s;}
.card:hover {transform: translateY(-2px); border-color: rgba(139,92,246,.6);}
.ring {width:78px; height:78px; border-radius:50%; flex:none; display:grid;
  place-items:center;}
.ring span {width:60px; height:60px; border-radius:50%; background:#0b1020;
  display:grid; place-items:center; font-weight:700; font-size:1.2rem;}
.rank {font-size:1.6rem; font-weight:800; color:#a78bfa; width:2rem;}
.meta {color:#94a3b8; font-size:.85rem;}
.badge {padding:.15rem .7rem; border-radius:8px; font-size:.78rem; font-weight:600;}
.stat {padding:1rem 1.2rem; border-radius:16px; background:rgba(255,255,255,.04);
  border:1px solid rgba(255,255,255,.08); text-align:center;}
.stat b {font-size:1.8rem; display:block;}
.stat small {color:#94a3b8;}
</style>
"""


def pills(items, css_class):
    if not items:
        return '<span class="meta">None</span>'
    return "".join(f'<span class="pill {css_class}">{escape(i)}</span>' for i in items)


def split(text):
    return [s.strip() for s in text.split(",") if s.strip()]


def run_analysis(files, job):
    results, failures = [], []
    with tempfile.TemporaryDirectory() as tmp:
        for name, data in files:
            path = Path(tmp) / Path(name).name
            path.write_bytes(data)
            try:
                resume = parse_resume_file(path)
                result = match_resume(resume, job)
                result["report"] = build_report(resume, result)
                result["parsed"] = resume
                results.append(result)
            except ResumeAnalyzerError as error:
                failures.append((name, str(error)))
    return sorted(results, key=lambda r: r["score"], reverse=True), failures


def show_card(rank, r):
    color = COLORS[r["recommendation"]]
    st.markdown(
        f"""<div class="card"><div class="rank">#{rank}</div>
        <div class="ring" style="background:conic-gradient({color} {r['score']}%, #1e293b 0)">
        <span>{r['score']:.0f}</span></div>
        <div><div style="font-size:1.15rem;font-weight:600">{escape(str(r['candidate']))}</div>
        <div class="meta">{escape(r['email'] or 'No email found')} &nbsp;|&nbsp;
        {r['candidate_experience_years']} yrs exp</div>
        <span class="badge" style="background:{color}26;color:{color}">
        {r['recommendation']}</span></div></div>""",
        unsafe_allow_html=True,
    )
    with st.expander("View full analysis"):
        for key, label in LABELS.items():
            part = r["breakdown"][key]
            st.caption(f"{label}: {part['percent']}% match ({part['points']}/{part['weight']} pts)")
            st.progress(min(int(part["percent"]), 100))
        st.markdown("**Required skills**<br>" + pills(r["matched_required"], "ok")
                    + pills(r["missing_required"], "miss"), unsafe_allow_html=True)
        st.markdown("**Preferred skills**<br>" + pills(r["matched_preferred"], "ok")
                    + pills(r["missing_preferred"], "miss"), unsafe_allow_html=True)
        for warning in r["parsed"]["warnings"]:
            st.warning(warning)
        st.download_button("Download report (.txt)", r["report"],
                           file_name=f"{rank}_{r['candidate']}_report.txt".replace(" ", "_"),
                           key=f"dl_{rank}")


def main():
    st.set_page_config(page_title="Intelligent Resume Analyzer", page_icon="📄", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown(
        '<div class="hero"><h1>Intelligent Resume Analyzer</h1>'
        "<p>Upload resumes, set the job, and get instant match scores, "
        "skill gaps and hiring recommendations.</p></div>",
        unsafe_allow_html=True,
    )

    with st.sidebar:
        st.header("Job requirements")
        title = st.text_input("Job title", "Python Developer (AI)")
        required = st.text_area("Required skills (comma separated)",
                                "python, sql, git, rest api, machine learning")
        preferred = st.text_area("Preferred skills", "docker, langchain, aws, fastapi")
        years = st.number_input("Minimum experience (years)", 0.0, 30.0, 3.0, 0.5)
        education = st.selectbox("Minimum education",
                                 ["none", "diploma", "bachelor", "master", "phd"], index=2)

    uploads = st.file_uploader("Upload resumes (PDF, DOCX, TXT)",
                               type=["pdf", "docx", "txt", "md"], accept_multiple_files=True)
    use_samples = st.checkbox("Or try with the 3 sample resumes")

    if st.button("Analyze candidates", type="primary", use_container_width=True):
        files = [(u.name, u.getvalue()) for u in uploads]
        if use_samples and SAMPLES.is_dir():
            files += [(p.name, p.read_bytes()) for p in sorted(SAMPLES.glob("*.txt"))]
        try:
            job = validate_job({"title": title, "required_skills": split(required),
                                "preferred_skills": split(preferred),
                                "min_experience_years": years, "education": education})
        except ResumeAnalyzerError as error:
            st.error(str(error))
            return
        if not files:
            st.info("Please upload at least one resume or tick the sample option.")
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
    stats = [(len(results), "Candidates"), (max(scores), "Top score"),
             (round(sum(scores) / len(scores), 1), "Average score"),
             (sum(s >= 65 for s in scores), "Shortlisted (65+)")]
    for col, (value, label) in zip(cols, stats):
        col.markdown(f'<div class="stat"><b>{value}</b><small>{label}</small></div>',
                     unsafe_allow_html=True)

    st.subheader("Leaderboard")
    for rank, result in enumerate(results, 1):
        show_card(rank, result)

    clean = [{k: v for k, v in r.items() if k not in ("report", "parsed")} for r in results]
    left, right = st.columns(2)
    left.download_button("Download results (.json)",
                         json.dumps({"job": job["title"], "results": clean}, indent=2),
                         file_name="results.json", use_container_width=True)
    right.download_button("Download shortlist summary (.txt)",
                          build_summary(clean, job["title"]),
                          file_name="summary.txt", use_container_width=True)


main()
