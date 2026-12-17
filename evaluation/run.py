"""Compares search by meaning with plain word matching.

Run with:  python -m evaluation.run
The first run downloads the embedding model (about 80 MB).
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from resume_analyzer.ai.embeddings import MiniLmEmbedder, Vector
from resume_analyzer.ai.semantic import RELATED_THRESHOLD, SemanticMatcher

CASES = Path(__file__).parent / "cases.json"
# The build fails below these values.
MIN_HIT_AT_3 = 0.8
MIN_PRECISION = 0.9

Scorer = Callable[[str, str], float]


@dataclass(frozen=True)
class Scores:
    """Share of questions whose right passage came first or in the top 3."""

    hit_at_1: float
    hit_at_3: float


def dot(a: Vector, b: Vector) -> float:
    """Cosine similarity, because MiniLM vectors have length 1."""
    return sum(x * y for x, y in zip(a, b, strict=True))


def shared_words(query: str, passage: str) -> float:
    """Baseline: how many words of the query appear in the passage."""
    words = set(re.findall(r"[a-z]+", query.lower()))
    return len(words & set(re.findall(r"[a-z]+", passage.lower())))


def evaluate_search(cases: dict[str, Any], score: Scorer) -> Scores:
    """Rank every passage for every question and check the top results."""
    ranks = []
    for case in cases["questions"]:
        points = {
            key: score(case["query"], text)
            for key, text in cases["passages"].items()
        }
        target = points.pop(case["expected"])
        # Ties count against the method, so guessing is not rewarded.
        ranks.append(1 + sum(value >= target for value in points.values()))
    return Scores(
        sum(rank == 1 for rank in ranks) / len(ranks),
        sum(rank <= 3 for rank in ranks) / len(ranks),
    )


def main() -> int:
    """Print the results and return 1 if quality is too low."""
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    queries = {case["skill"] for case in cases["skills"]}
    texts = [
        *cases["passages"].values(),
        *(case["query"] for case in cases["questions"]),
        *(SemanticMatcher.query_for(skill) for skill in sorted(queries)),
    ]
    vectors = dict(zip(texts, MiniLmEmbedder().embed(texts), strict=True))

    def meaning(query: str, passage: str) -> float:
        return dot(vectors[query], vectors[passage])

    semantic = evaluate_search(cases, meaning)
    baseline = evaluate_search(cases, shared_words)
    print(
        f"{len(cases['questions'])} questions, {len(cases['passages'])}"
        " passages"
    )
    print("method          right first   right in top 3")
    print(
        f"word matching   {baseline.hit_at_1:>11.0%}"
        f"   {baseline.hit_at_3:>14.0%}"
    )
    print(
        f"meaning (AI)    {semantic.hit_at_1:>11.0%}"
        f"   {semantic.hit_at_3:>14.0%}"
    )

    flagged = correct = 0
    related = sum(case["related"] for case in cases["skills"])
    print("\nskill               similarity  label")
    for case in cases["skills"]:
        passage = cases["passages"][case["passage"]]
        value = meaning(SemanticMatcher.query_for(case["skill"]), passage)
        label = "related" if case["related"] else "unrelated"
        print(f"{case['skill']:<20}{value:>10.2f}  {label}")
        if value >= RELATED_THRESHOLD:
            flagged += 1
            correct += case["related"]
    precision = correct / flagged if flagged else 0.0
    print(
        f"\nthreshold {RELATED_THRESHOLD}: {precision:.0%} of the flagged"
        f" passages are related, and {correct / related:.0%} of the related"
        " ones are found"
    )
    good = semantic.hit_at_3 >= MIN_HIT_AT_3 and precision >= MIN_PRECISION
    print("PASSED" if good else "FAILED: quality is below the limit")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
