"""Reading resume files: one reader class for each kind of file."""

from __future__ import annotations

import re
import zipfile
from abc import ABC, abstractmethod
from collections.abc import Sequence
from html import unescape
from pathlib import Path
from typing import ClassVar

from .errors import ResumeReadError


class TextReader(ABC):
    """Base class for anything that turns a file into plain text."""

    extensions: ClassVar[frozenset[str]]

    @abstractmethod
    def read(self, path: Path) -> str:
        """Return the text of the file."""


class PdfReader(TextReader):
    """Reads PDF files that contain real text (not scanned images)."""

    extensions = frozenset({".pdf"})

    def read(self, path: Path) -> str:
        """Return the text of every page."""
        try:
            import pypdf
        except ImportError as exc:
            raise ResumeReadError(
                "Reading PDF files needs the 'pypdf' package. "
                "Run: pip install pypdf"
            ) from exc
        try:
            pages = pypdf.PdfReader(str(path)).pages
            return "\n".join((page.extract_text() or "") for page in pages)
        except Exception as exc:  # pypdf raises many different error types
            raise ResumeReadError(
                f"Could not read PDF '{path.name}': {exc}"
            ) from exc


class DocxReader(TextReader):
    """Reads Word files using only the standard library."""

    extensions = frozenset({".docx"})

    def read(self, path: Path) -> str:
        """Return the document text, one paragraph on each line."""
        try:
            with zipfile.ZipFile(path) as archive:
                xml = archive.read("word/document.xml").decode(
                    "utf-8", errors="ignore"
                )
        except (zipfile.BadZipFile, KeyError, OSError) as exc:
            raise ResumeReadError(
                f"'{path.name}' is not a valid .docx file."
            ) from exc
        xml = re.sub(r"</w:p>|<w:br\s*/>", "\n", xml)
        xml = re.sub(r"<w:tab\s*/>", "\t", xml)
        return unescape(re.sub(r"<[^>]+>", "", xml))  # drop all other tags


class PlainTextReader(TextReader):
    """Reads text and Markdown files in common encodings."""

    extensions = frozenset({".txt", ".md"})

    def read(self, path: Path) -> str:
        """Return the decoded text."""
        try:
            data = path.read_bytes()
        except OSError as exc:
            raise ResumeReadError(
                f"Could not read '{path.name}': {exc}"
            ) from exc
        if data.startswith((b"\xff\xfe", b"\xfe\xff")):
            return data.decode("utf-16", errors="ignore")
        try:
            return data.decode("utf-8-sig")
        except UnicodeDecodeError:  # older Windows text files
            return data.decode("cp1252", errors="ignore")


class ResumeReader:
    """Chooses the right reader for a file and checks the result."""

    def __init__(self, readers: Sequence[TextReader] | None = None) -> None:
        chosen = readers or (PdfReader(), DocxReader(), PlainTextReader())
        self._readers = {
            extension: reader
            for reader in chosen
            for extension in reader.extensions
        }

    @property
    def supported_extensions(self) -> list[str]:
        """File endings that can be read, in alphabetical order."""
        return sorted(self._readers)

    def find_files(self, folder: str | Path) -> list[Path]:
        """Return the supported resume files in a folder."""
        folder = Path(folder)
        if not folder.is_dir():
            raise ResumeReadError(f"Resume folder not found: {folder}")
        files = sorted(
            path
            for path in folder.iterdir()
            if path.suffix.lower() in self._readers
        )
        if not files:
            raise ResumeReadError(f"No resume files found in {folder}")
        return files

    def read(self, path: str | Path) -> str:
        """Return the plain text of a resume file."""
        path = Path(path)
        if not path.exists():
            raise ResumeReadError(f"File not found: {path}")
        if not path.is_file():
            raise ResumeReadError(f"Not a file: {path}")
        reader = self._readers.get(path.suffix.lower())
        if reader is None:
            raise ResumeReadError(
                f"Unsupported file type '{path.suffix.lower()}' for "
                f"'{path.name}'. "
                f"Use one of: {', '.join(self.supported_extensions)}"
            )
        text = reader.read(path)
        if not text.strip():
            raise ResumeReadError(
                f"'{path.name}' is empty (or has no readable text)."
            )
        return text
