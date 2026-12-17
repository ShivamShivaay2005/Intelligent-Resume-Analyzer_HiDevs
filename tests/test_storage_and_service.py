import json
from pathlib import Path

import pytest

from resume_analyzer.errors import JSONStorageError
from resume_analyzer.models import Job
from resume_analyzer.service import ScreeningService
from resume_analyzer.storage import FileStorage, ResultsRepository


def test_json_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "deep" / "data.json"
    storage = FileStorage()
    storage.save_json({"a": [1, 2], "b": "é"}, path)
    assert storage.load_json(path) == {"a": [1, 2], "b": "é"}
    assert list(path.parent.iterdir()) == [path]  # no temporary files left


@pytest.mark.parametrize(
    "content", [None, b"{oops", b"\xff\xfebad"], ids=["missing", "bad", "utf"]
)
def test_unreadable_json(tmp_path: Path, content: bytes | None) -> None:
    path = tmp_path / "data.json"
    if content is not None:
        path.write_bytes(content)
    with pytest.raises(JSONStorageError):
        FileStorage().load_json(path)


def test_data_that_cannot_be_saved(tmp_path: Path) -> None:
    with pytest.raises(JSONStorageError):
        FileStorage().save_json({"a": object()}, tmp_path / "a.json")
    (tmp_path / "file").write_text("x")
    with pytest.raises(JSONStorageError):
        FileStorage().save_text("x", tmp_path / "file" / "a.txt")


@pytest.mark.parametrize("data", [[1, 2], {}, {"results": [{"x": 1}]}])
def test_wrong_results_file(tmp_path: Path, data: object) -> None:
    path = tmp_path / "results.json"
    path.write_text(json.dumps(data))
    with pytest.raises(JSONStorageError, match="not a results file"):
        ResultsRepository().load(path)


def test_screening_is_saved_and_loaded(job: Job, tmp_path: Path) -> None:
    uploads = [
        ("same.txt", b"Priya Sharma\npriya1@x.com\nPython, SQL, Git"),
        ("same.txt", b"Priya Sharma\npriya2@x.com\nPython"),
        ("broken.pdf", b"junk"),
    ]
    outcome = ScreeningService().screen_uploads(uploads, job)
    assert [item.resume.email for item in outcome.ranked] == [
        "priya1@x.com",
        "priya2@x.com",
    ]
    assert [failure.file for failure in outcome.failures] == ["broken.pdf"]

    repository = ResultsRepository()
    repository.save(outcome, tmp_path)
    names = sorted(path.name for path in (tmp_path / "parsed").iterdir())
    assert names == ["priya_sharma.json", "priya_sharma_2.json"]
    title, rows = repository.load(tmp_path / "results.json")
    assert title == "Python Developer"
    assert len(rows) == 2


def test_report_explains_the_result(job: Job) -> None:
    text = b"Asha Rao\nPython, Docker\n1 years of experience"
    outcome = ScreeningService().screen_uploads([("a.txt", text)], job)
    report = outcome.candidates[0].report
    assert "Has 1 of 3 required skills." in report
    assert "Missing key skills: git, sql." in report
    assert "1.0 yrs short" in report
    assert "Bonus skills: docker." in report
    assert "Could not find an email address." in report
