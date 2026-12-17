"""Command-line entry point.

Examples:
    python main.py --resumes sample_data/resumes --job sample_data/job.json
    python main.py --resume resume.pdf --job sample_data/job.json
    python main.py --load-results output/results.json
"""

import sys

from resume_analyzer.cli import main

if __name__ == "__main__":
    sys.exit(main())
