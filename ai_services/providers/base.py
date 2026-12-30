"""Base AI provider interface and exception hierarchy."""

from abc import ABC, abstractmethod


class AIProviderError(Exception):
    """Generic AI provider error safe to handle in the runner."""


class AIRateLimit(AIProviderError):
    """Provider returned HTTP 429 / quota exhausted."""


class AITimeout(AIProviderError):
    """Provider call exceeded configured timeout."""


class BaseAIProvider(ABC):
    name: str = "base"
    model: str = ""

    @abstractmethod
    def generate_json(
        self,
        prompt: str,
        schema: dict | None = None,
        temperature: float = 0.2,
    ) -> tuple[str, int | None, int | None]:
        """Return (raw_json_string, tokens_in, tokens_out).

        Raises AIProviderError subclasses on failure.
        """
