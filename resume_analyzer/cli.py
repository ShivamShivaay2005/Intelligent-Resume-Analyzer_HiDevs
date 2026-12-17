"""Command-line tool for the Intelligent Resume Analyzer."""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from .errors import ResumeAnalyzerError
from .models import Job
from .readers import ResumeReader
from .report import ReportBuilder
from .service import ScreeningService
from .storage import FileStorage, ResultsRepository


class CommandLineApp:
    """Connects command-line options to the screening service."""

    def __init__(self) -> None:
        self._reader = ResumeReader()
        self._repository = ResultsRepository()
        self._service = ScreeningService()

    @staticmethod
    def build_parser() -> argparse.ArgumentParser:
        """Describe the available options."""
        parser = argparse.ArgumentParser(
            description="Intelligent Resume Analyzer"
        )
        source = parser.add_mutually_exclusive_group()
        source.add_argument("--resumes", help="folder containing resume files")
        source.add_argument("--resume", help="a single resume file")
        source.add_argument(
            "--load-results", help="show a summary from a saved results.json"
        )
        parser.add_argument("--job", help="job description JSON file")
        parser.add_argument(
            "--out", default="output", help="output folder (default: output)"
        )
        parser.add_argument(
            "--verbose", action="store_true", help="show detailed log messages"
        )
        return parser

    def show_saved(self, path: str) -> int:
        """Print the shortlist from an earlier run."""
        title, rows = self._repository.load(path)
        print(ReportBuilder().shortlist(rows, title))
        return 0

    def analyze(self, files: Sequence[Path], job_file: str, out: str) -> int:
        """Screen the files, print the results and save everything."""
        job = Job.from_dict(FileStorage().load_json(job_file))
        print(f"Analysing {len(files)} resume(s)...")
        outcome = self._service.screen(files, job)
        for failure in outcome.failures:
            print(f"  [skipped] {failure.file}: {failure.error}")
        for item in outcome.candidates:
            row = item.result.row
            print(
                f"  [done]    {row.candidate}: {row.score}"
                f" -> {row.recommendation}"
            )
        if not outcome.candidates:  # keep earlier saved results
            return 1
        self._repository.save(outcome, out)
        print(f"\n{outcome.summary}\n\nSaved everything in: {out}/")
        return 0

    def run(self, argv: Sequence[str] | None = None) -> int:
        """Run the tool and return its exit code."""
        parser = self.build_parser()
        args = parser.parse_args(argv)
        logging.basicConfig(
            level=logging.INFO if args.verbose else logging.ERROR,
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        )
        if not args.load_results and not (
            args.job and (args.resumes or args.resume)
        ):
            parser.error("give --job and either --resumes or --resume")
        try:
            if args.load_results:
                return self.show_saved(args.load_results)
            files = (
                self._reader.find_files(args.resumes)
                if args.resumes
                else [Path(args.resume)]
            )
            return self.analyze(files, args.job, args.out)
        except ResumeAnalyzerError as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for the command line."""
    return CommandLineApp().run(argv)
