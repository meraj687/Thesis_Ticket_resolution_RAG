"""
Ollama Client

Thin wrapper around the local Ollama daemon.

The client never raises: if Ollama is unreachable, the model has not been
pulled, or the response has an unexpected shape, generate() returns an empty
string. RecommendationService treats an empty answer as "no LLM output" and
falls back to the retrieved knowledge records, so the API keeps working with
retrieval-only recommendations instead of returning HTTP 500.
"""

from __future__ import annotations

import os

import ollama

from app.core.logger import get_logger

logger = get_logger("ollama")


class OllamaClient:
    """Handles communication with the local Ollama model."""

    def __init__(self, model: str | None = None, timeout: int = 120):
        self.model = model or os.getenv("OLLAMA_MODEL", "llama3.2")
        self.timeout = timeout
        self.last_error: str | None = None
        # The module-level ollama.chat() has no timeout, so a hung daemon
        # would block the request indefinitely. A Client carries one.
        self.client = ollama.Client(timeout=timeout)

    def is_available(self) -> bool:
        """True when the Ollama daemon answers a list request."""
        try:
            self.client.list()
            return True
        except Exception as exc:  # noqa: BLE001 - daemon down, wrong port, ...
            self.last_error = str(exc)
            return False

    def generate(self, prompt: str) -> str:
        """Return the model's raw text answer, or '' if generation failed."""
        self.last_error = None

        try:
            response = self.client.chat(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                # the prompt asks for a JSON object; make the model comply
                format="json",
                options={"temperature": 0},
            )
        except Exception as exc:  # noqa: BLE001 - any transport/daemon failure
            self.last_error = f"{type(exc).__name__}: {exc}"
            logger.warning(
                "Generation failed, falling back to retrieval-only output - %s",
                self.last_error,
            )
            return ""

        try:
            return response["message"]["content"]
        except (KeyError, TypeError) as exc:
            self.last_error = f"Unexpected Ollama response shape: {exc}"
            logger.warning("%s", self.last_error)
            return ""
