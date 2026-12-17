"""The screening workflow used by both the web app and the command line."""

from __future__ import annotations

import logging
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from .errors import ResumeAnalyzerError
from .matcher import ResumeMatcher
from .models import Job, JsonObject, MatchResult, Resume
from .parser import ResumeParser
from .report import ReportBuilder

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ScreenedCandidate:
    """Everything known about one candidate after screening."""

    resume: Resume
    result: MatchResult
    report: str
    text: str
    candidate_id: str = "0"


@dataclass(frozen=True)
class Failure:
    """A resume that could not be read, and why."""

    file: str
    error: str


@dataclass(frozen=True)
class ScreeningOutcome:
    """The result of screening a group of resumes for one job."""

    job: Job
    candidates: tuple[ScreenedCandidate, ...]
    failures: tuple[Failure, ...]
    summary: str

    @property
    def ranked(self) -> list[ScreenedCandidate]:
        """Candidates sorted by score, best first."""
        return sorted(
            self.candidates, key=lambda item: item.result.score, reverse=True
        )

    def to_dict(self) -> JsonObject:
        """Return plain data that can be saved as JSON."""
        return {
            "job": self.job.title,
            "results": [item.result.to_dict() for item in self.candidates],
            "failures": [
                {"file": item.file, "error": item.error}
                for item in self.failures
            ],
        }


class ScreeningService:
    """Parses, scores and reports on resumes for a job."""

    def __init__(
        self,
        parser: ResumeParser | None = None,
        matcher: ResumeMatcher | None = None,
        reporter: ReportBuilder | None = None,
    ) -> None:
        self._parser = parser or ResumeParser()
        self._matcher = matcher or ResumeMatcher()
        self._reporter = reporter or ReportBuilder()

    def screen_one(
        self, path: str | Path, job: Job, candidate_id: str = "0"
    ) -> ScreenedCandidate:
        """Screen a single resume; raises an error if it cannot be read."""
        path = Path(path)
        text = self._parser.reader.read(path)
        resume = self._parser.parse_text(text, path.name, job.skills)
        result = self._matcher.match(resume, job)
        report = self._reporter.candidate_report(resume, result)
        return ScreenedCandidate(resume, result, report, text, candidate_id)

    def screen(self, paths: Iterable[Path], job: Job) -> ScreeningOutcome:
        """Screen many resumes; one bad file does not stop the rest."""
        candidates: list[ScreenedCandidate] = []
        failures: list[Failure] = []
        for number, path in enumerate(paths):
            try:
                candidates.append(self.screen_one(path, job, str(number)))
            except ResumeAnalyzerError as error:
                logger.warning("A resume was skipped: %s", error)
                failures.append(Failure(path.name, str(error)))
        logger.info(
            "Screened %d resumes, %d skipped", len(candidates), len(failures)
        )
        summary = self._reporter.shortlist(
            (item.result.row for item in candidates), job.title
        )
        return ScreeningOutcome(
            job, tuple(candidates), tuple(failures), summary
        )

    def screen_uploads(
        self, uploads: Iterable[tuple[str, bytes]], job: Job
    ) -> ScreeningOutcome:
        """Screen files held in memory, given as (file name, content)."""
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for number, (name, data) in enumerate(uploads):
                # A folder each, so equal file names cannot clash.
                path = Path(tmp) / str(number) / Path(name).name
                path.parent.mkdir()
                path.write_bytes(data)
                paths.append(path)
            return self.screen(paths, job)
