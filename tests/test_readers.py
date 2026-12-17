import zipfile
from pathlib import Path

import pytest

from resume_analyzer.application_kit import ApplicationKitBuilder
from resume_analyzer.errors import ResumeReadError
from resume_analyzer.exporters import PdfExporter
from resume_analyzer.models import Resume
from resume_analyzer.readers import ResumeReader


@pytest.fixture
def reader() -> ResumeReader:
    return ResumeReader()


@pytest.mark.parametrize(
    "data",
    ["José".encode(), "José".encode("utf-16"), "José".encode("cp1252")],
    ids=["utf-8", "utf-16", "windows"],
)
def test_text_encodings(
    reader: ResumeReader, tmp_path: Path, data: bytes
) -> None:
    path = tmp_path / "resume.txt"
    path.write_bytes(data)
    assert reader.read(path) == "José"


def test_docx_keeps_lines_and_symbols(
    reader: ResumeReader, tmp_path: Path
) -> None:
    path = tmp_path / "resume.docx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "word/document.xml",
            "<w:p><w:t>Asha Rao</w:t></w:p><w:p><w:t>R&amp;D</w:t></w:p>",
        )
    assert reader.read(path).split("\n")[:2] == ["Asha Rao", "R&D"]


def test_pdf_text_is_read(reader: ResumeReader, tmp_path: Path) -> None:
    kit = ApplicationKitBuilder().build(Resume("r.txt", name="Asha Rao"), "")
    path = tmp_path / "resume.pdf"
    path.write_bytes(PdfExporter().export(kit))
    assert "Asha Rao" in reader.read(path)


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("missing.txt", None, "File not found"),
        ("photo.png", b"x", "Unsupported file type"),
        ("empty.txt", b"  \n", "is empty"),
        ("broken.pdf", b"junk", "Could not read PDF"),
        ("broken.docx", b"junk", "not a valid .docx"),
    ],
)
def test_bad_files_explain_the_problem(
    reader: ResumeReader,
    tmp_path: Path,
    name: str,
    content: bytes | None,
    message: str,
) -> None:
    path = tmp_path / name
    if content is not None:
        path.write_bytes(content)
    with pytest.raises(ResumeReadError, match=message):
        reader.read(path)


def test_folder_is_not_a_file(reader: ResumeReader, tmp_path: Path) -> None:
    with pytest.raises(ResumeReadError, match="Not a file"):
        reader.read(tmp_path)


def test_find_files(
    reader: ResumeReader, samples: Path, tmp_path: Path
) -> None:
    assert len(reader.find_files(samples)) == 3
    with pytest.raises(ResumeReadError, match="No resume files"):
        reader.find_files(tmp_path)
    with pytest.raises(ResumeReadError, match="folder not found"):
        reader.find_files(tmp_path / "nowhere")
