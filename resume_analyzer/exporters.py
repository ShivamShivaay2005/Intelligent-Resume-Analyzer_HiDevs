"""Saving an application kit as TXT, DOCX or PDF."""

from __future__ import annotations

from abc import ABC, abstractmethod
from io import BytesIO
from textwrap import wrap
from typing import ClassVar
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

from .application_kit import ApplicationKit

WORD_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CONTENT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
XML_NS = "http://www.w3.org/XML/1998/namespace"

ET.register_namespace("w", WORD_NS)
ET.register_namespace("", PKG_REL_NS)


class KitExporter(ABC):
    """Base class for every download format."""

    extension: ClassVar[str]
    mime: ClassVar[str]

    @property
    def label(self) -> str:
        """Name of the format shown on the download button."""
        return self.extension.upper()

    @abstractmethod
    def export(self, kit: ApplicationKit) -> bytes:
        """Return the content of the finished file."""


class TextExporter(KitExporter):
    """Plain text export."""

    extension = "txt"
    mime = "text/plain"

    def export(self, kit: ApplicationKit) -> bytes:
        """Return the kit as UTF-8 text."""
        return self.render(kit).encode("utf-8")

    def render(self, kit: ApplicationKit) -> str:
        """Return the kit as a string."""
        lines = [
            "TAILORED RESUME DRAFT",
            "=" * 64,
            kit.resume_draft,
            "",
            "APPLICATION KIT",
            "=" * 64,
            f"Target role: {kit.role}",
            f"Company: {kit.company}",
        ]
        if kit.coverage is not None:
            lines.append(f"Recognized job-skill coverage: {kit.coverage}%")
        lines += [
            "",
            "SUGGESTED RESUME STRUCTURE",
            kit.section_order,
            "",
            "SUMMARY STARTER",
            kit.summary,
            "",
            "COVER LETTER STARTER",
            kit.letter,
            "",
            "ACHIEVEMENT BULLET STARTER",
            kit.bullet_template,
            "",
            "TAILORING NOTES",
        ]
        lines.extend(f"- {note}" for note in kit.notes)
        lines += ["", "INTERVIEW PREP"]
        lines.extend(f"- {prompt}" for prompt in kit.interview_prompts)
        lines += [
            "",
            (
                "Drafts use resume-listed information and placeholders. Verify"
                " all details before use."
            ),
        ]
        return "\n".join(lines)


class DocxExporter(KitExporter):
    """Word export built with only the standard library."""

    extension = "docx"
    mime = (
        "application/vnd.openxmlformats-officedocument"
        ".wordprocessingml.document"
    )

    def export(self, kit: ApplicationKit) -> bytes:
        """Return the kit as a Word document."""
        return self._package(self._document(kit))

    @staticmethod
    def _word_paragraph(
        body: ET.Element, text: str, font_size: int = 22, bold: bool = False
    ) -> None:
        """Add one paragraph to the document."""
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

    def _document(self, kit: ApplicationKit) -> ET.Element:
        """Build the document text."""
        document = ET.Element(f"{{{WORD_NS}}}document")
        body = ET.SubElement(document, f"{{{WORD_NS}}}body")
        self._word_paragraph(body, "TAILORED RESUME DRAFT", 32, True)
        for line in kit.resume_draft.splitlines() or [""]:
            self._word_paragraph(
                body, line, 22, line.isupper() and len(line) < 48
            )
        self._word_paragraph(body, "")
        self._word_paragraph(body, "APPLICATION KIT", 32, True)
        self._word_paragraph(body, f"Target role: {kit.role}")
        self._word_paragraph(body, f"Company: {kit.company}")
        if kit.coverage is not None:
            self._word_paragraph(
                body, f"Recognized job-skill coverage: {kit.coverage}%"
            )
        self._word_paragraph(body, "Suggested resume structure", 24, True)
        self._word_paragraph(body, kit.section_order)
        self._word_paragraph(body, "Summary starter", 24, True)
        for line in kit.summary.splitlines() or [""]:
            self._word_paragraph(body, line)
        self._word_paragraph(body, "Cover letter starter", 24, True)
        for line in kit.letter.splitlines() or [""]:
            self._word_paragraph(body, line)
        self._word_paragraph(body, "Achievement bullet starter", 24, True)
        self._word_paragraph(body, kit.bullet_template)
        self._word_paragraph(body, "Tailoring notes", 24, True)
        for note in kit.notes:
            self._word_paragraph(body, "• " + note)
        self._word_paragraph(body, "Interview prep", 24, True)
        for prompt in kit.interview_prompts:
            self._word_paragraph(body, "• " + prompt)
        section = ET.SubElement(body, f"{{{WORD_NS}}}sectPr")
        page_size = ET.SubElement(section, f"{{{WORD_NS}}}pgSz")
        page_size.set(f"{{{WORD_NS}}}w", "12240")
        page_size.set(f"{{{WORD_NS}}}h", "15840")
        return document

    @staticmethod
    def _package(document: ET.Element) -> bytes:
        """Zip the document with the small files that Word needs."""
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
                ET.tostring(
                    content_types, encoding="utf-8", xml_declaration=True
                ),
            )
            archive.writestr(
                "_rels/.rels",
                ET.tostring(
                    relationships, encoding="utf-8", xml_declaration=True
                ),
            )
            archive.writestr(
                "word/document.xml",
                ET.tostring(document, encoding="utf-8", xml_declaration=True),
            )
        return output.getvalue()


class PdfExporter(KitExporter):
    """Compact, text-only PDF export without external packages."""

    extension = "pdf"
    mime = "application/pdf"

    @staticmethod
    def _pdf_literal(text: str) -> str:
        """Escape text for use inside a PDF string."""
        value = text.encode("cp1252", errors="replace").decode("latin-1")
        return (
            value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        )

    def export(self, kit: ApplicationKit) -> bytes:
        """Return the kit as a PDF."""
        text = TextExporter().render(kit)
        text = text.replace("→", "->").replace("•", "-").replace("\t", "  ")
        lines: list[str] = []
        for line in text.splitlines():
            lines.extend(
                wrap(
                    line,
                    width=92,
                    break_long_words=True,
                    break_on_hyphens=False,
                )
                if line
                else [""]
            )
        pages = [
            lines[index : index + 50] for index in range(0, len(lines), 50)
        ] or [[""]]

        objects: dict[int, bytes] = {
            1: b"<< /Type /Catalog /Pages 2 0 R >>",
            3: (
                b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica"
                b" /Encoding /WinAnsiEncoding >>"
            ),
        }
        page_ids = []
        for index, page_lines in enumerate(pages):
            page_id = 4 + index * 2
            content_id = page_id + 1
            page_ids.append(page_id)
            commands = ["BT", "/F1 10 Tf", "50 750 Td", "14 TL"]
            commands.extend(
                f"({self._pdf_literal(line)}) Tj T*" for line in page_lines
            )
            commands.append("ET")
            stream = "\n".join(commands).encode("latin-1")
            objects[page_id] = (
                "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792]"
                " /Resources << /Font << /F1 3 0 R >> >> /Contents"
                f" {content_id} 0 R >>"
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
