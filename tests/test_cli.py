from pathlib import Path

import pytest

from resume_analyzer.cli import main


def test_folder_run_and_reload(
    samples: Path,
    job_file: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    args = ["--resumes", str(samples), "--job", str(job_file)]
    assert main([*args, "--out", str(tmp_path)]) == 0
    assert "Priya Sharma: 100.0 -> Strongly Recommended" in (
        capsys.readouterr().out
    )
    assert main(["--load-results", str(tmp_path / "results.json")]) == 0
    assert "Rahul Verma" in capsys.readouterr().out


def test_nothing_is_saved_when_every_file_fails(
    job_file: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "out"
    args = ["--resume", "missing.pdf", "--job", str(job_file)]
    assert main([*args, "--out", str(out)]) == 1
    assert "[skipped]" in capsys.readouterr().out
    assert not out.exists()


def test_errors_are_printed(
    samples: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["--resumes", str(samples), "--job", "nope.json"]) == 1
    assert "JSON file not found" in capsys.readouterr().err


def test_missing_options_show_help() -> None:
    with pytest.raises(SystemExit) as error:
        main([])
    assert error.value.code == 2


@pytest.mark.usefixtures("fake_embeddings")
def test_ai_options(
    samples: Path,
    job_file: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    args = ["--resumes", str(samples), "--job", str(job_file)]
    args += ["--out", str(tmp_path), "--related", "--ask", "Who knows SQL?"]
    assert main(args) == 0
    output = capsys.readouterr().out
    assert "Related experience for missing skills" in output
    assert "  [1] " in output
    assert main([*args, "--write-answer"]) == 1
    assert "Set GROQ_API_KEY" in capsys.readouterr().err
