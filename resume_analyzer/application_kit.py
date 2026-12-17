"""Local, evidence-based drafts for a job-specific application kit."""

from io import BytesIO
from textwrap import wrap
from zipfile import ZIP_DEFLATED, ZipFile
from xml.etree import ElementTree as ET

from .parser import split_sections
from .skills_db import display_name

WORD_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CONTENT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
XML_NS = "http://www.w3.org/XML/1998/namespace"

ET.register_namespace("w", WORD_NS)
ET.register_namespace("", PKG_REL_NS)


def _resume_draft(parsed, raw_text, role, career_stage, summary, focus_skills):
    sections = split_sections(raw_text)
    header = [
        line.strip()
        for line in sections.pop("header", "").splitlines()
        if line.strip()
    ]
    personal = [parsed.get("name") or "[Your name]"]
    contact = [
        value for value in (parsed.get("email"), parsed.get("phone")) if value
    ]
    if contact:
        personal.append(" | ".join(contact))
    known_header = {value.casefold() for value in personal if value}
    for line in header:
        if line.casefold() in known_header:
            continue
        if (
            parsed.get("email")
            and parsed["email"].casefold() in line.casefold()
        ):
            continue
        if parsed.get("phone") and parsed["phone"] in line:
            continue
        personal.append(line)

    parts = ["\n".join(personal)]
    if role and role != "[Target role]":
        parts.append(f"TARGET ROLE\n{role}")

    def append_section(name, heading=None):
        content = sections.pop(name, "").strip()
        if content:
            parts.append(
                f"{heading or name.replace('_', ' ').title()}\n{content}"
            )

    def append_summary_and_skills():
        parts.append(f"SUMMARY\n{summary}")
        labels = [display_name(skill) for skill in focus_skills]
        if labels:
            parts.append("CORE SKILLS\n" + " · ".join(labels))
        append_section("skills", "ORIGINAL SKILL DETAILS")
        append_section("summary", "EXISTING PROFILE / OBJECTIVE — REVIEW")

    if career_stage == "Student / early-career":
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


def build_application_kit(
    parsed,
    role="",
    company="",
    career_stage="Student / early-career",
    match=None,
    raw_text="",
):
    """Create summary and cover-letter starters from resume facts."""
    role = role.strip() or "[Target role]"
    company = company.strip() or "[Company]"
    name = parsed.get("name") or "[Your name]"
    resume_skills = list(parsed.get("skills", []))

    matched = []
    missing = []
    if match:
        matched = match["matched_required"] + match["matched_preferred"]
        missing = match["missing_required"] + match["missing_preferred"]
    focus = list(dict.fromkeys(matched + resume_skills))
    focus_labels = [display_name(skill) for skill in focus[:6]]
    skills_text = (
        ", ".join(focus_labels) if focus_labels else "[Add relevant skills]"
    )

    years = float(parsed.get("experience_years") or 0)
    if career_stage == "Student / early-career":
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
        ", ".join(focus_labels[:4]) if focus_labels else "[relevant skills]"
    )
    letter = (
        f"Dear Hiring Team at {company},\n\nI am applying for the {role}"
        f" position. My resume lists skills in {letter_skills}. I would like"
        " to highlight [a real project, course, internship, or work example]"
        " where I [describe your contribution] and achieved [add a verified"
        " result].\n\nI would welcome the opportunity to discuss how my"
        " background fits this role. Thank you for your time.\n\nKind"
        f" regards,\n{name}"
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
        "Keep the final resume in a simple, single-column ATS-friendly layout."
    )

    interview_prompts = [
        f"Prepare a real STAR example that demonstrates {display_name(skill)}."
        for skill in matched[:3]
    ]
    for skill in missing[:2]:
        interview_prompts.append(
            f"Review the {display_name(skill)} requirement. If you have"
            " related coursework or project work, prepare a truthful example;"
            " otherwise explain how you would approach learning it."
        )
    if not interview_prompts:
        interview_prompts.append(
            "Prepare one concise example of a project, challenge, your"
            " contribution, and its result."
        )

    if career_stage == "Student / early-career":
        section_order = (
            "Suggested section order: Education → Projects → Summary → Skills"
            " → Experience."
        )
    else:
        section_order = (
            "Suggested section order: Summary → Skills → Experience → Projects"
            " → Education."
        )

    known_total = len(matched) + len(missing)
    coverage = round(100 * len(matched) / known_total) if known_total else None
    draft = _resume_draft(parsed, raw_text, role, career_stage, summary, focus)
    return {
        "role": role,
        "company": company,
        "name": name,
        "matched": [display_name(skill) for skill in matched],
        "missing": [display_name(skill) for skill in missing],
        "coverage": coverage,
        "summary": summary,
        "letter": letter,
        "resume_draft": draft,
        "notes": notes,
        "bullet_template": (
            "[Action verb] [what you did] using [skill/tool], resulting in "
            "[a real, measurable outcome]."
        ),
        "interview_prompts": interview_prompts,
        "section_order": section_order,
    }


def application_kit_text(kit, summary=None, letter=None, resume_draft=None):
    """Return a plain-text export of the application kit."""
    summary = summary if summary is not None else kit["summary"]
    letter = letter if letter is not None else kit["letter"]
    resume_draft = (
        resume_draft if resume_draft is not None else kit["resume_draft"]
    )
    lines = [
        "TAILORED RESUME DRAFT",
        "=" * 64,
        resume_draft,
        "",
        "APPLICATION KIT",
        "=" * 64,
        f"Target role: {kit['role']}",
        f"Company: {kit['company']}",
    ]
    if kit["coverage"] is not None:
        lines.append(f"Recognized job-skill coverage: {kit['coverage']}%")
    lines += [
        "",
        "SUGGESTED RESUME STRUCTURE",
        kit["section_order"],
        "",
        "SUMMARY STARTER",
        summary,
        "",
        "COVER LETTER STARTER",
        letter,
        "",
        "ACHIEVEMENT BULLET STARTER",
        kit["bullet_template"],
        "",
        "TAILORING NOTES",
    ]
    lines.extend(f"- {note}" for note in kit["notes"])
    lines += ["", "INTERVIEW PREP"]
    lines.extend(f"- {prompt}" for prompt in kit["interview_prompts"])
    lines += [
        "",
        (
            "Drafts use resume-listed information and placeholders. Verify all"
            " details before use."
        ),
    ]
    return "\n".join(lines)


def _word_paragraph(body, text, font_size=22, bold=False):
    paragraph = ET.SubElement(body, f"{{{WORD_NS}}}p")
    run = ET.SubElement(paragraph, f"{{{WORD_NS}}}r")
    properties = ET.SubElement(run, f"{{{WORD_NS}}}rPr")
    if bold:
        ET.SubElement(properties, f"{{{WORD_NS}}}b")
    size = ET.SubElement(properties, f"{{{WORD_NS}}}sz")
    size.set(f"{{{WORD_NS}}}val", str(font_size))
    value = ET.SubElement(run, f"{{{WORD_NS}}}t")
    value.set(f"{{{XML_NS}}}space", "preserve")
    value.text = text


def application_kit_docx(kit, summary=None, letter=None, resume_draft=None):
    """Build a small DOCX using only the Python standard library."""
    summary = summary if summary is not None else kit["summary"]
    letter = letter if letter is not None else kit["letter"]
    resume_draft = (
        resume_draft if resume_draft is not None else kit["resume_draft"]
    )

    document = ET.Element(f"{{{WORD_NS}}}document")
    body = ET.SubElement(document, f"{{{WORD_NS}}}body")
    _word_paragraph(body, "TAILORED RESUME DRAFT", 32, True)
    for line in resume_draft.splitlines() or [""]:
        _word_paragraph(body, line, 22, line.isupper() and len(line) < 48)
    _word_paragraph(body, "")
    _word_paragraph(body, "APPLICATION KIT", 32, True)
    _word_paragraph(body, f"Target role: {kit['role']}")
    _word_paragraph(body, f"Company: {kit['company']}")
    if kit["coverage"] is not None:
        _word_paragraph(
            body, f"Recognized job-skill coverage: {kit['coverage']}%"
        )
    _word_paragraph(body, "Suggested resume structure", 24, True)
    _word_paragraph(body, kit["section_order"])
    _word_paragraph(body, "Summary starter", 24, True)
    for line in summary.splitlines() or [""]:
        _word_paragraph(body, line)
    _word_paragraph(body, "Cover letter starter", 24, True)
    for line in letter.splitlines() or [""]:
        _word_paragraph(body, line)
    _word_paragraph(body, "Achievement bullet starter", 24, True)
    _word_paragraph(body, kit["bullet_template"])
    _word_paragraph(body, "Tailoring notes", 24, True)
    for note in kit["notes"]:
        _word_paragraph(body, "• " + note)
    _word_paragraph(body, "Interview prep", 24, True)
    for prompt in kit["interview_prompts"]:
        _word_paragraph(body, "• " + prompt)
    section = ET.SubElement(body, f"{{{WORD_NS}}}sectPr")
    page_size = ET.SubElement(section, f"{{{WORD_NS}}}pgSz")
    page_size.set(f"{{{WORD_NS}}}w", "12240")
    page_size.set(f"{{{WORD_NS}}}h", "15840")

    content_types = ET.Element(f"{{{CONTENT_NS}}}Types")
    ET.SubElement(
        content_types,
        f"{{{CONTENT_NS}}}Default",
        {
            "Extension": "rels",
            "ContentType": (
                "application/vnd.openxmlformats-package.relationships+xml"
            ),
        },
    )
    ET.SubElement(
        content_types,
        f"{{{CONTENT_NS}}}Default",
        {
            "Extension": "xml",
            "ContentType": "application/xml",
        },
    )
    ET.SubElement(
        content_types,
        f"{{{CONTENT_NS}}}Override",
        {
            "PartName": "/word/document.xml",
            "ContentType": (
                "application/vnd.openxmlformats-officedocument"
                ".wordprocessingml.document.main+xml"
            ),
        },
    )

    relationships = ET.Element(f"{{{PKG_REL_NS}}}Relationships")
    ET.SubElement(
        relationships,
        f"{{{PKG_REL_NS}}}Relationship",
        {
            "Id": "rId1",
            "Type": (
                "http://schemas.openxmlformats.org/officeDocument/2006"
                "/relationships/officeDocument"
            ),
            "Target": "word/document.xml",
        },
    )

    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        archive.writestr(
            "[Content_Types].xml",
            ET.tostring(content_types, encoding="utf-8", xml_declaration=True),
        )
        archive.writestr(
            "_rels/.rels",
            ET.tostring(relationships, encoding="utf-8", xml_declaration=True),
        )
        archive.writestr(
            "word/document.xml",
            ET.tostring(document, encoding="utf-8", xml_declaration=True),
        )
    return output.getvalue()


def _pdf_literal(text):
    value = text.encode("cp1252", errors="replace").decode("latin-1")
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def application_kit_pdf(kit, summary=None, letter=None, resume_draft=None):
    """Build a compact, text-only PDF export without external packages."""
    text = application_kit_text(kit, summary, letter, resume_draft)
    text = text.replace("→", "->").replace("•", "-").replace("\t", "  ")
    lines = []
    for line in text.splitlines():
        lines.extend(
            wrap(line, width=92, break_long_words=True, break_on_hyphens=False)
            if line
            else [""]
        )
    pages = [
        lines[index:index + 50] for index in range(0, len(lines), 50)
    ] or [[""]]

    objects = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        3: (
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding"
            b" /WinAnsiEncoding >>"
        ),
    }
    page_ids = []
    for index, page_lines in enumerate(pages):
        page_id = 4 + index * 2
        content_id = page_id + 1
        page_ids.append(page_id)
        commands = ["BT", "/F1 10 Tf", "50 750 Td", "14 TL"]
        commands.extend(f"({_pdf_literal(line)}) Tj T*" for line in page_lines)
        commands.append("ET")
        stream = "\n".join(commands).encode("latin-1")
        objects[page_id] = (
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources"
            f" << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>"
        ).encode("ascii")
        objects[content_id] = (
            f"<< /Length {len(stream)} >>\nstream\n".encode("ascii")
            + stream
            + b"\nendstream"
        )
    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    objects[2] = (
        f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode(
            "ascii"
        )
    )

    output = bytearray(b"%PDF-1.4\n")
    offsets = [0] * (max(objects) + 1)
    for object_id in range(1, max(objects) + 1):
        offsets[object_id] = len(output)
        output.extend(f"{object_id} 0 obj\n".encode("ascii"))
        output.extend(objects[object_id])
        output.extend(b"\nendobj\n")
    xref_offset = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    trailer = (
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF"
    ).encode("ascii")
    output.extend(trailer)
    return bytes(output)
