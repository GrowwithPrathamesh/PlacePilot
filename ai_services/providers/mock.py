"""Deterministic Mock AI provider for offline demos and automated tests."""

import json
from pathlib import Path

from .base import AIProviderError, BaseAIProvider


class MockProvider(BaseAIProvider):
    name = "mock"
    model = "mock-fixture-v1"

    def __init__(self, fixture_path: str | Path | None = None):
        default_path = Path(__file__).resolve().parents[1] / "fixtures" / "ai_mock.json"
        self.fixture_path = Path(fixture_path) if fixture_path else default_path

    def generate_json(
        self,
        prompt: str,
        schema: dict | None = None,
        temperature: float = 0.2,
    ) -> tuple[str, int | None, int | None]:
        if not self.fixture_path.exists():
            raise AIProviderError("Mock fixture file not found.")
        try:
            fixtures = json.loads(self.fixture_path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise AIProviderError("Could not read mock fixture JSON.") from exc

        task_key = "resume_analysis"
        marker = "TASK_KEY:"
        if marker in prompt:
            for line in prompt.splitlines():
                if line.strip().startswith(marker):
                    task_key = line.split(marker, 1)[1].strip()
                    break

        payload = fixtures.get(task_key)
        if payload is None:
            raise AIProviderError(f"No mock fixture for task '{task_key}'.")
        return json.dumps(payload), 0, 0
