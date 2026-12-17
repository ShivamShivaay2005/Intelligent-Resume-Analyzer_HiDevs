"""Saving and loading files safely."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .errors import JSONStorageError
from .models import ShortlistRow

if TYPE_CHECKING:
    from .service import ScreeningOutcome


class FileStorage:
    """Reads and writes text and JSON files with clear errors."""

    def save_text(self, text: str, path: str | Path) -> Path:
        """Save text, creating folders if needed."""
        path = Path(path)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temp = path.with_suffix(path.suffix + ".tmp")
            temp.write_text(text, encoding="utf-8")
            temp.replace(path)  # replace only after a complete write
        except OSError as exc:
            raise JSONStorageError(f"Could not save '{path}': {exc}") from exc
        return path

    def save_json(self, data: Any, path: str | Path) -> Path:
        """Save data as pretty JSON, creating folders if needed."""
        try:
            text = json.dumps(data, indent=2, ensure_ascii=False)
        except (TypeError, ValueError) as exc:
            raise JSONStorageError(f"Could not save '{path}': {exc}") from exc
        return self.save_text(text, path)

    def load_json(self, path: str | Path) -> Any:
        """Load a JSON file, explaining missing or broken files."""
        path = Path(path)
        if not path.exists():
            raise JSONStorageError(f"JSON file not found: {path}")
        try:
            return json.loads(path.read_text(encoding="utf-8-sig"))
        except UnicodeDecodeError as exc:
            raise JSONStorageError(
                f"'{path.name}' is not a UTF-8 text file."
            ) from exc
        except json.JSONDecodeError as exc:
            raise JSONStorageError(
                f"'{path.name}' is not valid JSON"
                f" (line {exc.lineno}): {exc.msg}"
            ) from exc
        except OSError as exc:
            raise JSONStorageError(f"Could not read '{path}': {exc}") from exc


class ResultsRepository:
    """Saves one screening run to a folder and loads it again."""

    def __init__(self, storage: FileStorage | None = None) -> None:
        self._storage = storage or FileStorage()

    def save(self, outcome: ScreeningOutcome, folder: str | Path) -> None:
        """Write every parsed resume and report, then the summary."""
        folder = Path(folder)
        used: set[str] = set()
        for item in outcome.candidates:
            stem = Path(item.resume.file).stem
            key = self._unique_name(item.resume.name or stem, used)
            self._storage.save_json(
                item.resume.to_dict(), folder / "parsed" / f"{key}.json"
            )
            self._storage.save_text(
                item.report, folder / "reports" / f"{key}_report.txt"
            )
        self._storage.save_text(outcome.summary, folder / "summary.txt")
        self._storage.save_json(outcome.to_dict(), folder / "results.json")

    def load(self, path: str | Path) -> tuple[str, list[ShortlistRow]]:
        """Return (job title, rows) from a saved results.json."""
        data = self._storage.load_json(path)
        try:
            rows = [
                ShortlistRow(
                    str(row["candidate"]),
                    float(row["score"]),
                    str(row["recommendation"]),
                )
                for row in data["results"]
            ]
            return str(data.get("job") or "Unknown job"), rows
        except (TypeError, KeyError, ValueError, AttributeError) as exc:
            raise JSONStorageError(
                f"'{Path(path).name}' is not a results file made by this tool."
            ) from exc

    @staticmethod
    def _unique_name(text: str, used: set[str]) -> str:
        """Make a file name that no other candidate in this run has."""
        base = re.sub(r"\W+", "_", text.lower()).strip("_") or "candidate"
        name, number = base, 2
        while name in used:
            name, number = f"{base}_{number}", number + 1
        used.add(name)
        return name
