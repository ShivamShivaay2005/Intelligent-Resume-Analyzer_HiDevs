"""Text shown before a resume is added."""

from __future__ import annotations

import streamlit as st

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


def landing_sections() -> None:
    """Show the feature list and FAQ before a resume is added."""
    st.markdown("### What we check")
    for col, (cat, items) in zip(st.columns(4), FEATURES.items(), strict=True):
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
