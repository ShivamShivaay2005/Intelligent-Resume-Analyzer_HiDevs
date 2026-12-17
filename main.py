"""Command-line tool for the Intelligent Resume Analyzer.

Examples:
    python main.py --resumes sample_data/resumes --job sample_data/job.json
    python main.py --resume resume.pdf --job sample_data/job.json
    python main.py --load-results output/results.json
"""

import argparse
import re
import sys
from pathlib import Path

from resume_analyzer.errors import ResumeAnalyzerError
from resume_analyzer.matcher import job_skills, match_resume, validate_job
from resume_analyzer.parser import SUPPORTED_EXTENSIONS, parse_resume_file
from resume_analyzer.report import build_report, build_summary
from resume_analyzer.storage import (
    load_json,
    load_results,
    save_json,
    save_text,
)


def find_resume_files(folder):
    """Return the supported resume files in a folder."""
    folder = Path(folder)
    if not folder.is_dir():
        raise ResumeAnalyzerError(f"Resume folder not found: {folder}")
    files = sorted(
        p for p in folder.iterdir() if p.suffix.lower() in SUPPORTED_EXTENSIONS
    )
    if not files:
        raise ResumeAnalyzerError(f"No resume files found in {folder}")
    return files


def unique_name(text, used):
    """Make a file name that no other candidate in this run has used."""
    base = re.sub(r"\W+", "_", str(text).lower()).strip("_") or "candidate"
    name, number = base, 2
    while name in used:
        name, number = f"{base}_{number}", number + 1
    used.add(name)
    return name


def analyze(resume_files, job_path, out_dir):
    """Parse, score and report on each resume; return (results, failures)."""
    job = validate_job(load_json(job_path))
    out_dir = Path(out_dir)
    results, failures, used_names = [], [], set()

    for path in resume_files:
        try:
            resume = parse_resume_file(path, job_skills(job))
            result = match_resume(resume, job)
        except ResumeAnalyzerError as error:
            failures.append({"file": Path(path).name, "error": str(error)})
            print(f"  [skipped] {Path(path).name}: {error}")
            continue

        key = unique_name(resume["name"] or Path(path).stem, used_names)
        save_json(resume, out_dir / "parsed" / f"{key}.json")
        save_text(
            build_report(resume, result),
            out_dir / "reports" / f"{key}_report.txt",
        )
        results.append(result)
        label = resume["name"] or path.name
        print(
            f"  [done]    {label}: {result['score']} ->"
            f" {result['recommendation']}"
        )

    if not results:  # nothing worked, so don't overwrite earlier saved results
        return results, failures

    summary = build_summary(results, job["title"])
    save_text(summary, out_dir / "summary.txt")
    print("\n" + summary)
    save_json(
        {"job": job["title"], "results": results, "failures": failures},
        out_dir / "results.json",
    )
    print(f"\nSaved everything in: {out_dir}/")
    return results, failures


def show_saved(path):
    """Print the shortlist from an earlier run."""
    data = load_results(path)
    print(build_summary(data["results"], data.get("job", "Unknown job")))


def main(argv=None):
    """Run the command-line tool and return its exit code."""
    parser = argparse.ArgumentParser(description="Intelligent Resume Analyzer")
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
    args = parser.parse_args(argv)

    try:
        if args.load_results:
            show_saved(args.load_results)
            return 0
        if not args.job or not (args.resumes or args.resume):
            parser.error("give --job and either --resumes or --resume")
        files = (
            find_resume_files(args.resumes)
            if args.resumes
            else [Path(args.resume)]
        )
        print(f"Analysing {len(files)} resume(s)...")
        results, _ = analyze(files, args.job, args.out)
        return 0 if results else 1
    except ResumeAnalyzerError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
