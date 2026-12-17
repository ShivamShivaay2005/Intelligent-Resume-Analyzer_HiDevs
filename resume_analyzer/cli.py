"""Command-line tool for the Intelligent Resume Analyzer."""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from .ai.assistant import RecruiterAssistant
from .ai.index import ResumeIndex
from .ai.llm import KEY_VARIABLE, GroqModel
from .ai.semantic import SemanticMatcher
from .errors import AiUnavailableError, ResumeAnalyzerError
from .models import Job
from .readers import ResumeReader
from .report import ReportBuilder
from .service import ScreeningOutcome, ScreeningService
from .skills_db import display_name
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
            "--related",
            action="store_true",
            help="use AI search to find experience related to missing skills",
        )
        parser.add_argument(
            "--ask", help="question to answer from the resumes with AI search"
        )
        parser.add_argument(
            "--write-answer",
            action="store_true",
            help=(
                "with --ask: send the passages found, without names or contact"
                " details, to Groq for a written answer (needs"
                f" {KEY_VARIABLE})"
            ),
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

    def analyze(self, files: Sequence[Path], args: argparse.Namespace) -> int:
        """Screen the files, print the results and save everything."""
        job = Job.from_dict(FileStorage().load_json(args.job))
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
        self._repository.save(outcome, args.out)
        print(f"\n{outcome.summary}\n\nSaved everything in: {args.out}/")
        if args.related or args.ask:
            self.use_ai(outcome, args)
        return 0

    @staticmethod
    def use_ai(outcome: ScreeningOutcome, args: argparse.Namespace) -> None:
        """Print AI search results; the saved scores stay the same."""
        model = GroqModel.from_environment() if args.write_answer else None
        if args.write_answer and model is None:
            raise AiUnavailableError(
                f"Set {KEY_VARIABLE} to use --write-answer."
            )
        index = ResumeIndex()
        index.add(outcome.candidates)
        if args.related:
            print("\nRelated experience for missing skills")
            matcher = SemanticMatcher(index)
            for candidate in outcome.ranked:
                for item in matcher.related(candidate):
                    print(
                        f"  {candidate.result.candidate} |"
                        f" {display_name(item.skill)}"
                        f" ({item.evidence.similarity:.2f}):"
                        f" {item.evidence.passage.text}"
                    )
        if args.ask:
            names = [item.result.candidate for item in outcome.candidates]
            answer = RecruiterAssistant(index, names, model).ask(args.ask)
            print(f"\nQuestion: {args.ask}")
            if answer.text:
                print(f"{answer.text}\n")
            for number, found in enumerate(answer.evidence, 1):
                print(
                    f"  [{number}] {found.passage.candidate},"
                    f" {found.passage.section} ({found.similarity:.2f}):"
                    f" {found.passage.text}"
                )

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
            return self.analyze(files, args)
        except ResumeAnalyzerError as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for the command line."""
    return CommandLineApp().run(argv)
