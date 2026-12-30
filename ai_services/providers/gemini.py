"""Google Gemini provider using the official google-genai Python SDK."""

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

from .base import AIProviderError, AIRateLimit, AITimeout, BaseAIProvider


class GeminiProvider(BaseAIProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str = "gemini-2.5-flash", timeout: int = 30):
        if not api_key:
            raise AIProviderError("GEMINI_API_KEY is not configured.")
        self.model = model or "gemini-2.5-flash"
        self.timeout = max(5, int(timeout))
        try:
            from google import genai
        except ImportError as exc:
            raise AIProviderError("google-genai package is not installed.") from exc
        self._genai = genai
        self.client = genai.Client(api_key=api_key)

    def _invoke(self, prompt: str, temperature: float):
        config = {
            "response_mime_type": "application/json",
            "temperature": min(0.2, max(0.0, float(temperature))),
        }
        return self.client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=config,
        )

    def generate_json(
        self,
        prompt: str,
        schema: dict | None = None,
        temperature: float = 0.2,
    ) -> tuple[str, int | None, int | None]:
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(self._invoke, prompt, temperature)
                response = future.result(timeout=self.timeout)
        except FuturesTimeoutError as exc:
            raise AITimeout(f"Gemini request exceeded {self.timeout}s timeout.") from exc
        except Exception as exc:
            msg = str(exc).lower()
            if "429" in msg or "quota" in msg or "rate" in msg or "resource_exhausted" in msg:
                raise AIRateLimit("Gemini rate limit or quota reached.") from exc
            if "timeout" in msg or "timed out" in msg or "deadline" in msg:
                raise AITimeout("Gemini request timed out.") from exc
            raise AIProviderError("Gemini request failed.") from exc

        text = getattr(response, "text", None)
        if not text:
            raise AIProviderError("Gemini returned an empty response.")

        tokens_in = None
        tokens_out = None
        usage = getattr(response, "usage_metadata", None)
        if usage is not None:
            tokens_in = getattr(usage, "prompt_token_count", None)
            tokens_out = getattr(usage, "candidates_token_count", None)

        return text, tokens_in, tokens_out
