"""Removing personal details before text is sent to an online service."""

from __future__ import annotations

import re
from collections.abc import Iterable

_PATTERNS = (
    (re.compile(r"[\w.%+-]+@[\w.-]+\.\w{2,}"), "[email]"),
    (re.compile(r"(?:https?://|www\.)[^\s,;)]+", re.IGNORECASE), "[link]"),
    (
        re.compile(r"\b(?:linkedin|github)\.com/[^\s,;)]+", re.IGNORECASE),
        "[link]",
    ),
    (re.compile(r"(?<!\w)\+?\(?\d[\d ().-]{8,}\d"), "[phone]"),
)


class Anonymizer:
    """Swaps names for labels, and can put the names back afterwards."""

    def __init__(self, names: Iterable[str]) -> None:
        unique = list(dict.fromkeys(name for name in names if name))
        self._labels = {
            name: f"Candidate {number}"
            for number, name in enumerate(unique, 1)
        }

    def hide(self, text: str) -> str:
        """Replace contact details and names (full, then single words)."""
        for pattern, label in _PATTERNS:
            text = pattern.sub(label, text)
        for name, label in self._labels.items():
            text = self._replace(text, name, label)
        for word, label in self._single_words().items():
            text = self._replace(text, word, label)
        return text

    def restore(self, text: str) -> str:
        """Put the full names back into an answer."""
        for name, label in self._labels.items():
            # A backslash would be special in the replacement text.
            safe_name = name.replace("\\", r"\\")
            text = re.sub(rf"\b{label}\b", safe_name, text)
        return text

    def _single_words(self) -> dict[str, str]:
        """First names and surnames that belong to only one candidate."""
        owners: dict[str, set[str]] = {}
        for name, label in self._labels.items():
            for word in name.split():
                if len(word) > 2:
                    owners.setdefault(word, set()).add(label)
        return {
            word: labels.copy().pop() if len(labels) == 1 else "[name]"
            for word, labels in owners.items()
        }

    @staticmethod
    def _replace(text: str, name: str, label: str) -> str:
        pattern = rf"(?<!\w){re.escape(name)}(?!\w)"
        return re.sub(pattern, label, text, flags=re.IGNORECASE)
