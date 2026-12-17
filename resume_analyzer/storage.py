"""Saving and loading files safely."""

import json
from pathlib import Path

from .errors import JSONStorageError


def save_text(text, path):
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


def save_json(data, path):
    """Save data as pretty JSON, creating folders if needed."""
    try:
        text = json.dumps(data, indent=2, ensure_ascii=False)
    except (TypeError, ValueError) as exc:
        raise JSONStorageError(f"Could not save '{path}': {exc}") from exc
    return save_text(text, path)


def load_json(path):
    """Load a JSON file, with clear errors for missing or broken files."""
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
            f"'{path.name}' is not valid JSON (line {exc.lineno}): {exc.msg}"
        ) from exc
    except OSError as exc:
        raise JSONStorageError(f"Could not read '{path}': {exc}") from exc


def load_results(path):
    """Load a saved results.json and check it has the expected contents."""
    data = load_json(path)
    results = data.get("results") if isinstance(data, dict) else None
    if not isinstance(results, list) or not all(
        isinstance(row, dict)
        and isinstance(row.get("score"), (int, float))
        and {"candidate", "recommendation"} <= set(row)
        for row in results
    ):
        raise JSONStorageError(
            f"'{Path(path).name}' is not a results file made by this tool."
        )
    return data
