"""Central AI task runner with caching, retries, logging, and safe fallbacks."""

import hashlib
import json
import re
import time
import uuid
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from apps.core.models import AICache, AIRequestLog

from . import fallbacks, validators
from .providers.base import AIProviderError, AIRateLimit, AITimeout
from .providers.factory import get_provider


PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


class AIUnavailableError(Exception):
    """Raised when AI fails and fallback is disabled (maps to HTTP 503)."""


# Cache only non-personal outputs (never cache personal evaluation results across users)
CACHEABLE_TASKS = {"roadmap_text"}

TASKS = {
    "resume_analysis": ("resume.txt", validators.validate_resume, fallbacks.fallback_resume),
    "interview_question": ("interview_question.txt", validators.validate_interview_question, fallbacks.fallback_interview_question),
    "interview_evaluate": ("interview_eval.txt", validators.validate_interview_eval, fallbacks.fallback_interview_eval),
    "project_questions": ("project_questions.txt", validators.validate_project_questions, fallbacks.fallback_project_questions),
    "project_evaluate": ("project_eval.txt", validators.validate_project_eval, fallbacks.fallback_project_eval),
    "short_answer_eval": ("short_answer.txt", validators.validate_short_answer, fallbacks.fallback_short_answer),
    "roadmap_text": ("roadmap_text.txt", validators.validate_roadmap_text, fallbacks.fallback_roadmap_text),
}


def strip_code_fences(raw: str) -> str:
    text = (raw or "").strip()
    match = re.match(r"^```(?:json)?\s*([\s\S]*?)\s*```$", text, flags=re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return text


def render_prompt(template_name: str, payload: dict) -> str:
    tpl = (PROMPTS_DIR / template_name).read_text(encoding="utf-8")

    def replace(match: re.Match) -> str:
        key = match.group(1).strip()
        val = payload.get(key, "")
        if isinstance(val, (dict, list)):
            return json.dumps(val, ensure_ascii=False)
        return str(val)

    return re.sub(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}", replace, tpl)


def _log_request(
    task: str,
    provider_name: str,
    model_name: str,
    request_id: str,
    status: str,
    latency_ms: int,
    tokens_in: int | None = None,
    tokens_out: int | None = None,
    error_code: str = "",
) -> None:
    """Write metadata-only AIRequestLog entry (NO prompt text or PII)."""
    try:
        AIRequestLog.objects.create(
            task=task,
            provider=provider_name,
            model=model_name,
            request_id=request_id,
            status=status,
            latency_ms=max(0, int(latency_ms)),
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            error_code=(error_code or "")[:60],
        )
    except Exception:
        pass


def _cache_key(task: str, payload: dict) -> str:
    canonical = json.dumps({"task": task, "payload": payload}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def run_ai_task(task: str, payload: dict, user=None) -> dict:
    """Execute an AI task safely.

    Returns:
        {
          "data": <validated dict>,
          "meta": {
            "request_id": str,
            "source": "ai" | "fallback" | "cache" | "mock",
            "provider": str,
            "model": str,
            "disclaimer": str,
          }
        }
    """
    if task not in TASKS:
        raise ValueError(f"Unknown AI task: {task}")

    template_name, validator_fn, fallback_fn = TASKS[task]
    request_id = uuid.uuid4().hex[:12]
    prompt = render_prompt(template_name, payload)
    start = time.monotonic()

    # Check cache for cacheable non-personal tasks
    c_key = None
    if task in CACHEABLE_TASKS:
        c_key = _cache_key(task, payload)
        try:
            cached = AICache.objects.filter(
                cache_key=c_key,
                created_at__gte=timezone.now() - timedelta(days=7),
            ).first()
            if cached:
                latency = int((time.monotonic() - start) * 1000)
                _log_request(task, "cache", "cache", request_id, "CACHE_HIT", latency)
                return {
                    "data": cached.response_json,
                    "meta": {
                        "request_id": request_id,
                        "source": "cache",
                        "provider": "cache",
                        "model": "cache",
                        "disclaimer": "AI-generated feedback — verify important points.",
                    },
                }
        except Exception:
            pass

    max_retries = int(getattr(settings, "AI_MAX_RETRIES", 2))
    backoff_schedule = [1, 3, 5]
    last_error_code = ""
    provider_name = (getattr(settings, "AI_PROVIDER", "gemini") or "gemini").lower()
    model_name = getattr(settings, "GEMINI_MODEL", "gemini-2.5-flash")

    no_key = provider_name == "gemini" and not getattr(settings, "GEMINI_API_KEY", "")
    if no_key:
        max_retries = -1          # no API key configured: skip AI calls and use the built-in rule-based fallback
        last_error_code = "NO_API_KEY"

    for attempt in range(max_retries + 1):
        try:
            provider = get_provider()
            provider_name = provider.name
            model_name = provider.model
            raw, tokens_in, tokens_out = provider.generate_json(prompt, temperature=0.2)
            parsed = json.loads(strip_code_fences(raw))
            validated = validator_fn(parsed, payload)
            latency = int((time.monotonic() - start) * 1000)

            source = "mock" if provider.name == "mock" else "ai"
            status_label = "OK"
            _log_request(task, provider_name, model_name, request_id, status_label, latency, tokens_in, tokens_out)

            if c_key and source == "ai":
                try:
                    AICache.objects.update_or_create(
                        cache_key=c_key,
                        defaults={
                            "task": task,
                            "response_json": validated,
                        },
                    )
                except Exception:
                    pass

            disclaimer = (
                "Sample feedback (AI offline) — verify important points."
                if source == "mock"
                else "AI-generated feedback — verify important points."
            )
            return {
                "data": validated,
                "meta": {
                    "request_id": request_id,
                    "source": source,
                    "provider": provider_name,
                    "model": model_name,
                    "disclaimer": disclaimer,
                },
            }
        except AIRateLimit:
            last_error_code = "RATE_LIMIT"
        except AITimeout:
            last_error_code = "TIMEOUT"
        except json.JSONDecodeError:
            last_error_code = "INVALID_JSON"
        except ValueError:
            last_error_code = "SCHEMA_ERROR"
        except AIProviderError:
            last_error_code = "PROVIDER_ERROR"
        except Exception:
            last_error_code = "UNKNOWN_ERROR"

        if attempt < max_retries and provider_name != "mock":
            time.sleep(backoff_schedule[min(attempt, len(backoff_schedule) - 1)])

    latency = int((time.monotonic() - start) * 1000)
    if getattr(settings, "AI_DEMO_FALLBACK", True):
        data = validator_fn(fallback_fn(payload), payload)
        _log_request(task, provider_name, model_name, request_id, "FALLBACK", latency, error_code=last_error_code)
        return {
            "data": data,
            "meta": {
                "request_id": request_id,
                "source": "fallback",
                "provider": "fallback",
                "model": "deterministic-fallback",
                "disclaimer": (
                    "Basic offline analysis (no AI key configured). Add GEMINI_API_KEY in .env for full AI feedback."
                    if no_key else "Basic offline analysis (AI unavailable right now) — verify important points."
                ),
            },
        }

    _log_request(task, provider_name, model_name, request_id, "ERROR", latency, error_code=last_error_code)
    raise AIUnavailableError("AI service is temporarily unavailable. Please try again later.")
