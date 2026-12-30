"""AI provider factory configured strictly from Django settings."""

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from .base import BaseAIProvider
from .gemini import GeminiProvider
from .mock import MockProvider


def get_provider() -> BaseAIProvider:
    name = (getattr(settings, "AI_PROVIDER", "gemini") or "gemini").strip().lower()
    if name == "gemini":
        return GeminiProvider(
            api_key=getattr(settings, "GEMINI_API_KEY", ""),
            model=getattr(settings, "GEMINI_MODEL", "gemini-2.5-flash"),
            timeout=getattr(settings, "AI_TIMEOUT", 30),
        )
    if name == "mock":
        return MockProvider()
    raise ImproperlyConfigured(f"Unknown AI_PROVIDER: '{name}'. Use 'gemini' or 'mock'.")
