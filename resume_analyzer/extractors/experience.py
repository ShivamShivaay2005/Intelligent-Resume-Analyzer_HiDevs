"""Working out years of experience from statements and job dates."""

from __future__ import annotations

import math
import re
from datetime import date

from ..sections import SectionMap, SectionSplitter

_MONTH_NAMES = "jan feb mar apr may jun jul aug sep oct nov dec".split()
MONTHS = {name: number for number, name in enumerate(_MONTH_NAMES, 1)}
_MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?"
    r"|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?"
    r"|dec(?:ember)?)"
)
_YEAR = r"(?:19|20)\d{2}"
# Jan 2021 | Jan '21 | 03/2021 | 01/03/2021 | 2021-03 | 2021
_DATE = (
    rf"(?:{_MONTH}\.?,?[\s-]*(?:{_YEAR}|['’]?\d{{2}}(?!\d))"
    rf"|(?:\d{{1,2}}[/.])?(?:0?[1-9]|1[0-2])[/.-]{_YEAR}"
    rf"|{_YEAR}[/.-](?:0[1-9]|1[0-2])(?!\d)"
    rf"|{_YEAR})"
)
_PRESENT = (
    r"(?:present|current(?:ly)?|now|today|ongoing|(?:till\s+|to\s+)?date"
    r"|till\s+now)"
)
RANGE_RE = re.compile(
    rf"(?<![\w/])(?P<start>{_DATE})"
    r"\s*(?:-|–|—|\bto\b|\buntil\b|\btill\b)\s*"
    rf"(?:(?P<present>{_PRESENT})\b|(?P<end>{_DATE}))",
    re.IGNORECASE,
)
_NUMBER_WORDS = {
    word: number
    for number, word in enumerate(
        "one two three four five six seven eight nine ten".split(), 1
    )
}
_NUMBER = rf"(\d+(?:\.\d+)?|{'|'.join(_NUMBER_WORDS)})"
_UNIT = r"(years?|yrs?|months?)"
STATED_RE = re.compile(
    rf"\b{_NUMBER}\s*\+?\s*{_UNIT}['’]?\s*(?:of\s+)?(?:[\w-]+\s+){{0,3}}?"
    r"experience"
    rf"|experience\s*(?:of|:)?\s*{_NUMBER}\s*\+?\s*{_UNIT}",
    re.IGNORECASE,
)
# "a company with 20 years of experience" is not about the candidate
_EMPLOYER_RE = re.compile(
    r"\b(?:company|firm|agency|organi[sz]ation|startup|business|team"
    r"|client)\b[^.\n]{0,30}$",
    re.IGNORECASE,
)
MAX_YEARS = 60


class ExperienceExtractor:
    """Adds up job dates and compares them with stated experience."""

    def __init__(
        self,
        splitter: SectionSplitter | None = None,
        today: date | None = None,
    ) -> None:
        self._splitter = splitter or SectionSplitter()
        self._fixed_today = today

    @property
    def today(self) -> date:
        """The date that "Present" stands for."""
        return self._fixed_today or date.today()

    def extract(self, text: str, sections: SectionMap | None = None) -> float:
        """Best guess of total years of experience."""
        if sections is None:
            sections = self._splitter.split(text)
        computed = self.years_from_dates(sections.get("experience", ""))
        return round(max([computed, *self._stated_years(text)]), 1)

    def years_from_dates(self, text: str) -> float:
        """Add up ranges ('Jan 2019 - Present'), ignoring overlaps."""
        this_month = self.today.year * 12 + self.today.month
        spans: list[tuple[int, int]] = []
        for match in RANGE_RE.finditer(text):
            start = self._month_number(match["start"], default_month=1)
            end = this_month
            if match["end"]:  # future months do not count
                end = min(
                    self._month_number(match["end"], default_month=12),
                    this_month,
                )
            if end >= start:
                spans.append((start, end))
        return self._merged_months(spans) / 12

    @staticmethod
    def _merged_months(spans: list[tuple[int, int]]) -> int:
        """Count the months covered, counting overlaps once."""
        merged: list[tuple[int, int]] = []
        for start, end in sorted(spans):
            if merged and start <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], end))
            else:
                merged.append((start, end))
        # +1 because both the first and the last month count
        return sum(end - start + 1 for start, end in merged)

    def _month_number(self, text: str, default_month: int) -> int:
        """Turn one matched date into a running month number."""
        lowered = text.lower()
        full_year = re.search(_YEAR, lowered)
        if full_year:
            year = int(full_year.group(0))
        else:  # Jan '21
            short = int(lowered[-2:])
            year = 2000 + short
            if short > self.today.year % 100 + 10:
                year -= 100
        if lowered[:3] in MONTHS:
            return year * 12 + MONTHS[lowered[:3]]
        rest = re.findall(r"\d+", lowered.replace(str(year), " ", 1))
        return year * 12 + (int(rest[-1]) if rest else default_month)

    @staticmethod
    def _stated_years(text: str) -> list[float]:
        """Every 'N years/months of experience' the candidate states."""
        stated: list[float] = []
        for match in STATED_RE.finditer(text):
            if _EMPLOYER_RE.search(text[: match.start()]):
                continue
            number = (match.group(1) or match.group(3)).lower()
            unit = (match.group(2) or match.group(4)).lower()
            years = float(_NUMBER_WORDS.get(number, number))
            if unit.startswith("month"):
                years /= 12
            if math.isfinite(years) and years <= MAX_YEARS:
                stated.append(years)
        return stated
