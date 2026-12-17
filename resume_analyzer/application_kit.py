"""Local, evidence-based drafts for a job-specific application kit."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .models import MatchResult, Resume
from .sections import SectionSplitter
from .skills_db import display_name


class CareerStage(str, Enum):
    """Decides the order of the sections in the drafts."""

    EARLY = "Student / early-career"
    EXPERIENCED = "Experienced professional"


@dataclass(frozen=True)
class ApplicationKit:
    """Editable drafts and notes for one application."""

    role: str
    company: str
    name: str
    matched: tuple[str, ...]
    missing: tuple[str, ...]
    coverage: int | None
    summary: str
    letter: str
    resume_draft: str
    notes: tuple[str, ...]
    bullet_template: str
    interview_prompts: tuple[str, ...]
    section_order: str


class ApplicationKitBuilder:
    """Writes drafts using only facts found in the resume."""

    def __init__(self, splitter: SectionSplitter | None = None) -> None:
        self._splitter = splitter or SectionSplitter()

    def build(
        self,
        resume: Resume,
        raw_text: str,
        role: str = "",
        company: str = "",
        career_stage: CareerStage = CareerStage.EARLY,
        match: MatchResult | None = None,
    ) -> ApplicationKit:
        """Create the resume, summary and cover-letter starters."""
        role = role.strip() or "[Target role]"
        company = company.strip() or "[Company]"
        name = resume.name or "[Your name]"
        resume_skills = list(resume.skills)

        matched = list(match.matched) if match else []
        missing = list(match.missing) if match else []
        focus = list(dict.fromkeys(matched + resume_skills))
        focus_labels = [display_name(skill) for skill in focus[:6]]
        skills_text = (
            ", ".join(focus_labels)
            if focus_labels
            else "[Add relevant skills]"
        )

        years = resume.experience_years
        if career_stage is CareerStage.EARLY:
            opening = f"Student or early-career candidate targeting {role}"
        else:
            opening = f"Professional targeting {role}"
        if years > 0:
            opening += (
                f", with {years:g} years of experience indicated on the resume"
            )
        summary = (
            f"{opening}. Resume-listed skills include {skills_text}. "
            "[Add one verified project or accomplishment and its outcome.]"
        )

        letter_skills = (
            ", ".join(focus_labels[:4])
            if focus_labels
            else "[relevant skills]"
        )
        letter = (
            f"Dear Hiring Team at {company},\n\nI am applying for the {role}"
            f" position. My resume lists skills in {letter_skills}. I would"
            " like to highlight [a real project, course, internship, or work"
            " example] where I [describe your contribution] and achieved [add"
            " a verified result].\n\nI would welcome the opportunity to"
            " discuss how my background fits this role. Thank you for your"
            f" time.\n\nKind regards,\n{name}"
        )

        notes = []
        if matched:
            notes.append(
                "Bring these already-listed skills forward: "
                + ", ".join(display_name(skill) for skill in matched)
                + "."
            )
        if missing:
            notes.append(
                "Add these job keywords only if you can support them with real"
                " coursework, projects, or experience: "
                + ", ".join(display_name(skill) for skill in missing)
                + "."
            )
        if not notes:
            notes.append(
                "Paste a job description to see recognized keyword matches and"
                " gaps."
            )
        notes.append(
            "Replace every bracketed prompt with specific, accurate details."
        )
        notes.append(
            "Keep the final resume in a simple, single-column ATS-friendly"
            " layout."
        )

        interview_prompts = [
            "Prepare a real STAR example that demonstrates"
            f" {display_name(skill)}."
            for skill in matched[:3]
        ]
        for skill in missing[:2]:
            interview_prompts.append(
                f"Review the {display_name(skill)} requirement. If you have"
                " related coursework or project work, prepare a truthful"
                " example; otherwise explain how you would approach"
                " learning it."
            )
        if not interview_prompts:
            interview_prompts.append(
                "Prepare one concise example of a project, challenge, your"
                " contribution, and its result."
            )

        if career_stage is CareerStage.EARLY:
            section_order = (
                "Suggested section order: Education → Projects → Summary →"
                " Skills → Experience."
            )
        else:
            section_order = (
                "Suggested section order: Summary → Skills → Experience →"
                " Projects → Education."
            )

        known_total = len(matched) + len(missing)
        coverage = (
            round(100 * len(matched) / known_total) if known_total else None
        )
        draft = self._resume_draft(
            resume, raw_text, role, career_stage, summary, focus
        )
        return ApplicationKit(
            role=role,
            company=company,
            name=name,
            matched=tuple(display_name(skill) for skill in matched),
            missing=tuple(display_name(skill) for skill in missing),
            coverage=coverage,
            summary=summary,
            letter=letter,
            resume_draft=draft,
            notes=tuple(notes),
            bullet_template=(
                "[Action verb] [what you did] using [skill/tool], resulting in"
                " [a real, measurable outcome]."
            ),
            interview_prompts=tuple(interview_prompts),
            section_order=section_order,
        )

    def _resume_draft(
        self,
        resume: Resume,
        raw_text: str,
        role: str,
        career_stage: CareerStage,
        summary: str,
        focus_skills: list[str],
    ) -> str:
        """Rebuild the resume in the suggested order, keeping its own text."""
        sections = self._splitter.split(raw_text)
        header = [
            line.strip()
            for line in sections.pop("header", "").splitlines()
            if line.strip()
        ]
        personal = [resume.name or "[Your name]"]
        contact = [value for value in (resume.email, resume.phone) if value]
        if contact:
            personal.append(" | ".join(contact))
        known_header = {value.casefold() for value in personal if value}
        for line in header:
            if line.casefold() in known_header:
                continue
            if resume.email and resume.email.casefold() in line.casefold():
                continue
            if resume.phone and resume.phone in line:
                continue
            personal.append(line)

        parts = ["\n".join(personal)]
        if role and role != "[Target role]":
            parts.append(f"TARGET ROLE\n{role}")

        def append_section(name: str, heading: str | None = None) -> None:
            content = sections.pop(name, "").strip()
            if content:
                parts.append(
                    f"{heading or name.replace('_', ' ').title()}\n{content}"
                )

        def append_summary_and_skills() -> None:
            parts.append(f"SUMMARY\n{summary}")
            labels = [display_name(skill) for skill in focus_skills]
            if labels:
                parts.append("CORE SKILLS\n" + " · ".join(labels))
            append_section("skills", "ORIGINAL SKILL DETAILS")
            append_section("summary", "EXISTING PROFILE / OBJECTIVE — REVIEW")

        if career_stage is CareerStage.EARLY:
            append_section("education")
            append_section("projects")
            append_summary_and_skills()
            append_section("experience")
        else:
            append_summary_and_skills()
            append_section("experience")
            append_section("projects")
            append_section("education")
        for name, content in sections.items():
            content = content.strip()
            if content:
                parts.append(f"{name.replace('_', ' ').title()}\n{content}")
        return "\n\n".join(parts)
