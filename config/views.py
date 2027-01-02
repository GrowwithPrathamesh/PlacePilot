import mimetypes
from pathlib import Path
from django.conf import settings
from django.db import connection
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import redirect
from django.views.decorators.csrf import ensure_csrf_cookie


TEMPLATES_ROOT = Path(settings.TEMPLATES_DIR).resolve()
STATIC_ROOT_DIR = Path(settings.STATIC_DIR).resolve()

# Clean URL -> frontend HTML file mapping (all 32 screens + entry)
PAGE_ROUTES = {
    "index.html": "index.html",
    "login": "auth/login.html",
    "register": "auth/register.html",
    "forgot-password": "auth/forgot-password.html",
    "pending": "auth/pending.html",
        # Community
    "community": "community.html",
    # Student (14)
    "student/dashboard": "student/dashboard.html",
    "student/profile": "student/profile.html",
    "student/career-goals": "student/career-goals.html",
    "student/skill-assessment": "student/skill-assessment.html",
    "student/skill-gap": "student/skill-gap.html",
    "student/roadmap": "student/roadmap.html",
    "student/assessments": "student/assessments.html",
    "student/companies": "student/companies.html",
    "student/resume": "student/resume-analysis.html",
    "student/resume-analysis": "student/resume-analysis.html",
    "student/projects": "student/github-projects.html",
    "student/github-projects": "student/github-projects.html",
    "student/interviews": "student/mock-interviews.html",
    "student/mock-interviews": "student/mock-interviews.html",
    "student/readiness": "student/readiness.html",
    "student/eligibility": "student/eligibility.html",
    "student/eligibility-privacy": "student/eligibility.html",
    "student/privacy": "student/privacy.html",
    # TPO (6)
    "tpo/dashboard": "tpo/dashboard.html",
    "tpo/students": "tpo/students.html",
    "tpo/drives": "tpo/drives.html",
    "tpo/bottlenecks": "tpo/bottlenecks.html",
    "tpo/analytics": "tpo/analytics.html",
    "tpo/training": "tpo/training.html",
    # Faculty (4)
    "faculty/dashboard": "faculty/dashboard.html",
    "faculty/students": "faculty/students.html",
    "faculty/skill-gaps": "faculty/skill-gaps.html",
    "faculty/suggestions": "faculty/suggestions.html",
    # Admin (6) — served under /manage/* to avoid conflicting with Django /admin/
    "manage/dashboard": "manage/dashboard.html",
    "manage/users": "manage/users.html",
    "manage/institution": "manage/institution.html",
    "manage/master-data": "manage/master-data.html",
    "manage/config": "manage/system-config.html",
    "manage/system-config": "manage/system-config.html",
    "manage/audit-logs": "manage/audit-logs.html",
}


@ensure_csrf_cookie
def serve_root(request):
    return _send(TEMPLATES_ROOT, "index.html")


@ensure_csrf_cookie
def serve_page(request, route_key: str):
    key = route_key.strip("/")
    rel = PAGE_ROUTES.get(key)
    if not rel:
        raise Http404("Page not found")
    blocked = _page_access_redirect(request, key)
    if blocked:
        return blocked
    return _send(TEMPLATES_ROOT, rel)


PROTECTED_AREAS = {"student": "STUDENT", "tpo": "TPO", "faculty": "FACULTY", "manage": "ADMIN"}


def _page_access_redirect(request, key: str):
    """The server decides who may open a dashboard page; JavaScript guards are only a convenience."""
    user = request.user
    area = key.split("/")[0]
    if key == "pending":
        return None if user.is_authenticated else redirect("/login")
    if area not in PROTECTED_AREAS:
        return None
    if not user.is_authenticated or user.account_status in ("REJECTED", "SUSPENDED"):
        return redirect(f"/login?next=/{key}")
    if user.account_status == "PENDING":
        return redirect("/pending")
    if user.role != PROTECTED_AREAS[area]:
        return redirect("/login")
    return None


def serve_asset(request, folder: str, asset_path: str):
    """/css/... and /js/... are served from the static/ folder."""
    if folder not in ("css", "js", "img", "assets"):
        raise Http404("Not found")
    response = _send(STATIC_ROOT_DIR, f"{folder}/{asset_path}")
    response["Cache-Control"] = "public, max-age=300, must-revalidate"
    return response


def health(request):
    """Used by Render health checks: confirms the app can reach its database."""
    try:
        connection.ensure_connection()
    except Exception:
        return JsonResponse({"status": "database unavailable"}, status=503)
    return JsonResponse({"status": "ok"})


def serve_favicon(request):
    return _send(STATIC_ROOT_DIR, "img/favicon.ico")


def _send(root: Path, relative_path: str):
    candidate = (root / relative_path).resolve()
    if not candidate.is_relative_to(root):          # path-traversal guard (Windows + Linux)
        raise Http404("Invalid path")
    if not candidate.is_file():
        raise Http404("File not found")
    types = {".js": "application/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
             ".html": "text/html; charset=utf-8", ".svg": "image/svg+xml", ".ico": "image/x-icon", ".png": "image/png"}
    content_type = types.get(candidate.suffix) or mimetypes.guess_type(str(candidate))[0] or "application/octet-stream"
    return FileResponse(open(candidate, "rb"), content_type=content_type)


def redirect_to_login(request):
    return redirect("/login")
