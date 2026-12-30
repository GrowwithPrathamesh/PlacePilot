"""SSRF-safe GitHub REST API fetcher with 6-hour caching.

Only calls https://api.github.com. Never clones or executes repository code.
"""

import base64
import re
from datetime import timedelta

import requests
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.projects.models import RepoCache

API_BASE = "https://api.github.com"
REPO_RE = re.compile(r"^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$")
ALLOWED_EXT = {
    ".py",
    ".java",
    ".js",
    ".ts",
    ".jsx",
    ".tsx",
    ".html",
    ".css",
    ".sql",
    ".md",
    ".json",
    ".xml",
    ".yml",
    ".yaml",
}
SKIP_DIRS = ("node_modules/", "venv/", ".venv/", ".git/", "dist/", "build/", "__pycache__/", "target/", "migrations/")
SKIP_FILENAMES = ("package-lock.json", "yarn.lock", "bun.lock", "poetry.lock", "pnpm-lock.yaml")
PRIORITY_KEYWORDS = (
    "app.py",
    "manage.py",
    "server.py",
    "server.ts",
    "server.js",
    "main.java",
    "index.js",
    "index.ts",
    "models.py",
    "views.py",
    "urls.py",
    "routes",
    "controller",
    "service",
    "auth",
    "config",
    "settings.py",
    "schema",
    "readme.md",
)


class RepoNotAccessibleError(Exception):
    """Repository returned 404 or is private."""


class GitHubRateLimitError(Exception):
    """GitHub API rate limit exhausted."""


class GitHubUpstreamError(Exception):
    """Network or upstream GitHub failure."""


def parse_repo_url(url: str) -> tuple[str, str]:
    match = REPO_RE.match((url or "").strip())
    if not match:
        raise ValidationError("Enter a valid public GitHub repository URL (https://github.com/owner/repo).")
    return match.group(1), match.group(2)


def _headers(etag: str | None = None) -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "PlacePilot-App/2.0",
    }
    token = getattr(settings, "GITHUB_TOKEN", "")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if etag:
        headers["If-None-Match"] = etag
    return headers


def _gh_get(path: str, etag: str | None = None) -> tuple[dict | list | None, str]:
    timeout = int(getattr(settings, "GITHUB_API_TIMEOUT", 15))
    try:
        resp = requests.get(f"{API_BASE}{path}", headers=_headers(etag), timeout=timeout)
    except requests.RequestException as exc:
        raise GitHubUpstreamError("Could not reach GitHub API. Please try again.") from exc

    if resp.status_code == 304:
        return None, etag or ""
    if resp.status_code == 404:
        raise RepoNotAccessibleError("We could not access this repository. Make sure it is public.")
    if resp.status_code in (403, 429) and resp.headers.get("X-RateLimit-Remaining") == "0":
        raise GitHubRateLimitError("GitHub rate limit reached. Try again in a few minutes.")
    if resp.status_code >= 400:
        raise GitHubUpstreamError("GitHub API returned an unexpected error.")
    return resp.json(), resp.headers.get("ETag", "")


def _file_score(path: str, contribution_hint: str = "") -> int:
    lower = path.lower()
    score = 0
    for kw in PRIORITY_KEYWORDS:
        if kw in lower:
            score += 10
    if contribution_hint:
        for token in re.findall(r"[a-zA-Z0-9_]{3,}", contribution_hint.lower()):
            if token in lower:
                score += 15
    depth = path.count("/")
    score -= depth
    return score


def fetch_repository(repo_url: str, contribution_hint: str = "") -> dict:
    """Fetch public repo metadata, languages, README, tree, and up to 15 ranked source files."""
    owner, repo = parse_repo_url(repo_url)
    full_name = f"{owner}/{repo}".lower()
    ttl_hours = int(getattr(settings, "GITHUB_CACHE_TTL_HOURS", 6))
    max_files = int(getattr(settings, "GITHUB_MAX_FILES", 15))
    max_file_bytes = int(getattr(settings, "GITHUB_MAX_FILE_BYTES", 100_000))

    cached = RepoCache.objects.filter(repo_full_name=full_name).first()
    if cached and cached.fetched_at >= timezone.now() - timedelta(hours=ttl_hours):
        return cached.payload

    try:
        meta, etag = _gh_get(f"/repos/{owner}/{repo}", etag=cached.etag if cached else None)
        if meta is None and cached:
            cached.fetched_at = timezone.now()
            cached.save(update_fields=["fetched_at"])
            return cached.payload
    except GitHubRateLimitError:
        if cached:
            return cached.payload
        raise

    if not isinstance(meta, dict):
        raise RepoNotAccessibleError("We could not access this repository.")

    languages_raw, _ = _gh_get(f"/repos/{owner}/{repo}/languages")
    languages = languages_raw if isinstance(languages_raw, dict) else {}

    readme_text = ""
    try:
        readme_data, _ = _gh_get(f"/repos/{owner}/{repo}/readme")
        if isinstance(readme_data, dict) and readme_data.get("content"):
            decoded = base64.b64decode(readme_data["content"]).decode("utf-8", errors="ignore")
            readme_text = decoded[:8000]
    except Exception:
        readme_text = ""

    default_branch = meta.get("default_branch") or "HEAD"
    tree_paths: list[str] = []
    candidate_blobs: list[dict] = []
    try:
        tree_data, _ = _gh_get(f"/repos/{owner}/{repo}/git/trees/{default_branch}?recursive=1")
        if isinstance(tree_data, dict):
            for entry in tree_data.get("tree", []):
                if entry.get("type") != "blob":
                    continue
                p = str(entry.get("path", ""))
                if not p:
                    continue
                lower = p.lower()
                if any(lower.startswith(sd) or f"/{sd}" in lower for sd in SKIP_DIRS):
                    continue
                filename = lower.rsplit("/", 1)[-1]
                if filename in SKIP_FILENAMES or "test" in filename:
                    continue
                ext = "." + filename.rsplit(".", 1)[-1] if "." in filename else ""
                tree_paths.append(p)
                size = int(entry.get("size") or 0)
                if ext in ALLOWED_EXT and 0 < size <= max_file_bytes:
                    candidate_blobs.append({"path": p, "size": size})
    except Exception:
        pass

    candidate_blobs.sort(key=lambda b: _file_score(b["path"], contribution_hint), reverse=True)
    files: list[dict] = []
    for blob in candidate_blobs[:max_files]:
        path = blob["path"]
        try:
            content_obj, _ = _gh_get(f"/repos/{owner}/{repo}/contents/{path}?ref={default_branch}")
            if isinstance(content_obj, dict) and content_obj.get("encoding") == "base64" and content_obj.get("content"):
                text = base64.b64decode(content_obj["content"]).decode("utf-8", errors="ignore")
                files.append({"path": path, "size": blob["size"], "content": text[:6000]})
        except Exception:
            continue

    payload = {
        "full_name": meta.get("full_name", f"{owner}/{repo}"),
        "description": meta.get("description") or "",
        "stars": int(meta.get("stargazers_count") or 0),
        "forks": int(meta.get("forks_count") or 0),
        "default_branch": default_branch,
        "languages": languages,
        "readme": readme_text,
        "tree_paths": tree_paths[:200],
        "files": files,
    }

    RepoCache.objects.update_or_create(
        repo_full_name=full_name,
        defaults={
            "etag": etag,
            "payload": payload,
            "fetched_at": timezone.now(),
        },
    )
    return payload
