"""Turning text into vectors that capture its meaning."""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any

from ..errors import AiUnavailableError

Vector = list[float]
MODEL_DIR_VARIABLE = "RESUME_ANALYZER_MODEL_DIR"


class Embedder(ABC):
    """Base class for every embedding model."""

    @abstractmethod
    def embed(self, texts: Sequence[str]) -> list[Vector]:
        """Return one vector for each text."""


@lru_cache(maxsize=1)
def _load_minilm(folder: str | None) -> Callable[[list[str]], Any]:
    """Load the model once; the first use downloads about 80 MB."""
    from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

    model = ONNXMiniLM_L6_V2(preferred_providers=["CPUExecutionProvider"])
    if folder:
        model.DOWNLOAD_PATH = Path(folder)
    return model


class MiniLmEmbedder(Embedder):
    """Runs all-MiniLM-L6-v2 on this computer; no text leaves it."""

    def embed(self, texts: Sequence[str]) -> list[Vector]:
        """Return one vector of 384 numbers for each text."""
        if not texts:
            return []
        try:
            model = _load_minilm(os.environ.get(MODEL_DIR_VARIABLE))
            return [[float(x) for x in row] for row in model(list(texts))]
        except ImportError as exc:
            raise AiUnavailableError(
                "AI search needs the 'chromadb' package. "
                "Run: python -m pip install -r requirements.txt"
            ) from exc
        except Exception as exc:  # download, checksum and runtime errors
            raise AiUnavailableError(
                "The AI search model could not be loaded. The first use needs"
                f" internet to download it. Details: {exc}"
            ) from exc
