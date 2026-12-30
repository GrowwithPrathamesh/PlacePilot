"""Authentication security helpers: lockout, reset tokens, safe URLs."""

import hashlib
import secrets
from datetime import timedelta
from urllib.parse import urlparse

from django.utils import timezone

from .models import LoginAttempt, PasswordResetToken

LOCKOUT_MAX_FAILURES = 5
LOCKOUT_WINDOW_MINUTES = 10
LOCKOUT_DURATION_MINUTES = 15
RESET_TOKEN_HOURS = 24


def hash_reset_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def is_login_locked(email: str) -> tuple[bool, int]:
    """Return (is_locked, remaining_seconds)."""
    email_norm = (email or "").strip().lower()
    if not email_norm:
        return False, 0
    window_start = timezone.now() - timedelta(minutes=LOCKOUT_WINDOW_MINUTES)
    recent_failures = list(
        LoginAttempt.objects.filter(
            email=email_norm,
            succeeded=False,
            created_at__gte=window_start,
        )
        .order_by("-created_at")[:LOCKOUT_MAX_FAILURES]
    )
    if len(recent_failures) < LOCKOUT_MAX_FAILURES:
        return False, 0
    last_failure_time = recent_failures[0].created_at
    unlock_at = last_failure_time + timedelta(minutes=LOCKOUT_DURATION_MINUTES)
    now = timezone.now()
    if now < unlock_at:
        return True, int((unlock_at - now).total_seconds())
    return False, 0


def record_login_attempt(email: str, succeeded: bool, ip_address: str | None = None) -> None:
    LoginAttempt.objects.create(
        email=(email or "").strip().lower(),
        ip_address=ip_address,
        succeeded=bool(succeeded),
    )


def create_password_reset_token(user) -> str:
    raw = secrets.token_urlsafe(32)
    PasswordResetToken.objects.create(
        user=user,
        token_hash=hash_reset_token(raw),
        expires_at=timezone.now() + timedelta(hours=RESET_TOKEN_HOURS),
    )
    return raw


def verify_and_consume_reset_token(raw_token: str):
    if not raw_token:
        return None
    token_hash = hash_reset_token(raw_token.strip())
    record = (
        PasswordResetToken.objects.select_related("user")
        .filter(
            token_hash=token_hash,
            used_at__isnull=True,
            expires_at__gt=timezone.now(),
        )
        .first()
    )
    if not record:
        return None
    record.used_at = timezone.now()
    record.save(update_fields=["used_at"])
    return record.user


def get_client_ip(request) -> str | None:
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def is_safe_http_url(url: str) -> bool:
    if not url:
        return True
    parsed = urlparse(url.strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)
