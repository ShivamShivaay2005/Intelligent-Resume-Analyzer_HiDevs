"""Connecting to a language model that can write answers."""

from __future__ import annotations

import os
from abc import ABC, abstractmethod

from ..errors import AiUnavailableError

KEY_VARIABLE = "GROQ_API_KEY"
MODEL_VARIABLE = "GROQ_MODEL"
DEFAULT_MODEL = "openai/gpt-oss-120b"


class LanguageModel(ABC):
    """Base class for models that answer a prompt."""

    @abstractmethod
    def complete(self, instructions: str, message: str) -> str:
        """Return the model's reply."""


class GroqModel(LanguageModel):
    """Uses an open-weight model hosted by Groq."""

    def __init__(self, api_key: str, model: str = DEFAULT_MODEL) -> None:
        self._api_key = api_key
        self.model = model

    @classmethod
    def from_environment(cls) -> GroqModel | None:
        """Use the key from the environment, or None when there is none."""
        key = os.environ.get(KEY_VARIABLE, "").strip()
        if not key:
            return None
        model = os.environ.get(MODEL_VARIABLE, "").strip()
        return cls(key, model or DEFAULT_MODEL)

    def complete(self, instructions: str, message: str) -> str:
        """Return the model's reply, or raise a readable error."""
        try:
            import groq
        except ImportError as exc:
            raise AiUnavailableError(
                "Written answers need the 'groq' package. "
                "Run: python -m pip install -r requirements.txt"
            ) from exc
        try:
            with groq.Groq(
                api_key=self._api_key, timeout=30, max_retries=2
            ) as client:
                reply = client.chat.completions.create(
                    model=self.model,
                    temperature=0,
                    messages=[
                        {"role": "system", "content": instructions},
                        {"role": "user", "content": message},
                    ],
                )
        except groq.AuthenticationError as exc:
            raise AiUnavailableError(
                f"Groq did not accept the key in {KEY_VARIABLE}."
            ) from exc
        except groq.RateLimitError as exc:
            raise AiUnavailableError(
                "The Groq limit was reached. Please try again later."
            ) from exc
        except groq.NotFoundError as exc:
            raise AiUnavailableError(
                f"Groq does not offer the model '{self.model}'. Set"
                f" {MODEL_VARIABLE} to a current model."
            ) from exc
        except groq.GroqError as exc:
            raise AiUnavailableError(
                f"Groq could not answer ({type(exc).__name__})."
            ) from exc
        text = reply.choices[0].message.content if reply.choices else None
        if not text or not text.strip():
            raise AiUnavailableError("Groq returned an empty answer.")
        return text.strip()
