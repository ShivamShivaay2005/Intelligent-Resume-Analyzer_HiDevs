"""Finding the candidate's name, email and phone number."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator

from ..sections import SectionSplitter
from ..skills_db import ALIAS_TO_SKILL

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<!\d)\+?\(?\d[\d \t().-]{8,}\d")
YEAR_RANGE_RE = re.compile(r"(?:19|20)\d{2}\s*-\s*(?:19|20)\d{2}")

# Words that show a line is a heading, job title, place or employer.
NOT_A_NAME_WORDS = set(
    "resume curriculum vitae cv biodata profile summary objective contact "
    "email phone mobile address experience education skills details portfolio "
    "linkedin github "
    "engineer engineering developer development designer design manager "
    "management analyst analytics scientist science architect consultant "
    "specialist executive officer assistant associate intern trainee student "
    "graduate undergraduate fresher lead head director administrator admin "
    "accountant teacher professor lecturer tester programmer coder writer "
    "editor marketer marketing recruiter coordinator supervisor technician "
    "nurse freelancer freelance founder strategist artist illustrator "
    "photographer professional expert senior junior software web data full "
    "stack frontend backend product project business sales "
    "university college institute school academy technologies solutions "
    "services limited ltd pvt inc llp company studio "
    "india delhi mumbai bengaluru bangalore hyderabad chennai kolkata pune "
    "bhopal indore jaipur lucknow chandigarh punjab gujarat maharashtra "
    "karnataka kerala bihar patna noida gurgaon gurugram ahmedabad nagar "
    "road street usa uk canada australia london york singapore dubai "
    "pradesh tamil nadu bengal".split()
)
CREDENTIALS = set(
    "mba phd md pmp cpa ca cfa mca bca msc bsc btech mtech bdes mdes".split()
)
_NAME_LABEL_RE = re.compile(
    r"^\s*(?:full\s+name|candidate\s+name|name)\s*[:\-–]\s*", re.IGNORECASE
)
_NAME_SPLIT_RE = re.compile(r"[|•·,;:\t]|\s[-–—/]\s|\s{3,}")


class ContactExtractor:
    """Finds contact details, preferring a name that fits the email."""

    def __init__(self, splitter: SectionSplitter | None = None) -> None:
        self._splitter = splitter or SectionSplitter()

    def email(self, text: str) -> str | None:
        """Return the first email address in lower case, or None."""
        match = EMAIL_RE.search(text)
        return match.group(0).lower() if match else None

    def phone(self, text: str) -> str | None:
        """Return the first phone number, or None."""
        for match in PHONE_RE.finditer(text):
            digits = re.sub(r"\D", "", match.group(0))
            if YEAR_RANGE_RE.search(match.group(0)):
                continue
            if 10 <= len(digits) <= 13:
                return match.group(0).strip()
        return None

    def name(self, text: str, email: str | None = None) -> str | None:
        """Return the name written near the top, or one from the email."""
        return self.written_name(text, email) or self._name_from(email)

    def written_name(self, text: str, email: str | None = None) -> str | None:
        """Return the name as written in the resume, or None."""
        candidates = list(self._candidates(text, email))
        for name, in_email in candidates:
            if in_email:
                return name
        return candidates[0][0] if candidates else None

    @staticmethod
    def _name_from(email: str | None) -> str | None:
        """priya.sharma@x.com -> "Priya Sharma"."""
        if not email:
            return None
        parts = re.split(r"[\W\d_]+", email.split("@")[0])
        return " ".join(part.capitalize() for part in parts if part) or None

    @staticmethod
    def _is_name_word(word: str) -> bool:
        """True for letters (any language) plus full stops, ' and -."""
        return any(ch.isalpha() for ch in word) and all(
            ch in ".'’-" or unicodedata.category(ch)[0] in "LM" for ch in word
        )

    @staticmethod
    def _tidy_word(word: str) -> str:
        """PRIYA -> Priya and O'BRIEN -> O'Brien; mixed case is kept."""
        if word.isupper() or word.islower():
            return re.sub(
                r"[^\W\d_]+", lambda m: m.group(0).capitalize(), word
            )
        return word

    def _candidates(
        self, text: str, email: str | None
    ) -> Iterator[tuple[str, bool]]:
        """Yield (name, matches_email) for possible names near the top."""
        local = (email or "").split("@")[0]
        lines = [line for line in text.splitlines() if line.strip()][:8]
        for line in lines:
            if self._splitter.section_for(line):
                return
            labelled = bool(_NAME_LABEL_RE.match(line))
            for piece in _NAME_SPLIT_RE.split(_NAME_LABEL_RE.sub("", line)):
                candidate = self._check_piece(piece, local, labelled)
                if candidate:
                    yield candidate

    def _check_piece(
        self, piece: str, local: str, labelled: bool
    ) -> tuple[str, bool] | None:
        """Return (name, matches_email) if this text looks like a name."""
        words = piece.strip(" #*_").split()
        while words and words[-1].lower().replace(".", "") in CREDENTIALS:
            words.pop()
        if not 1 <= len(words) <= 4:
            return None
        if not all(self._is_name_word(word) for word in words):
            return None
        lowered = [word.lower().strip(".") for word in words]
        full_match = len(words) > 1 and all(w in local for w in lowered)
        if NOT_A_NAME_WORDS.intersection(lowered) and not full_match:
            return None
        if " ".join(lowered) in ALIAS_TO_SKILL:
            return None
        in_email = any(len(w) >= 3 and w in local for w in lowered)
        lower_case = any(word.islower() for word in words)
        if not (in_email or labelled) and (len(words) < 2 or lower_case):
            return None
        return " ".join(self._tidy_word(word) for word in words), in_email
