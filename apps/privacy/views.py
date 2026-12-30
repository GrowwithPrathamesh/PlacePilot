"""Privacy settings and data access history views."""

from django.utils import timezone
from rest_framework.views import APIView

from apps.accounts.audit import log_audit
from apps.accounts.permissions import IsStudent
from apps.accounts.security import get_client_ip
from apps.core.responses import api_error, api_ok

from .models import DataAccessLog, PrivacyPermission
from .scope import PRIVACY_CATEGORIES, ensure_default_privacy_rows

CATEGORY_LABELS = {
    "PROFILE": ("Basic Profile", "Name, department, batch, target role, and links"),
    "ACADEMIC": ("Academic Marks", "10th, 12th/diploma, CGPA, and backlogs (required for applying to drives)"),
    "RESUME": ("Resume & Analysis", "Uploaded resume PDF and AI feedback report"),
    "READINESS": ("Readiness Score", "Overall readiness score and category breakdown"),
    "ASSESSMENT": ("Assessments & Gaps", "Practice test scores, topic accuracy, and skill gaps"),
    "INTERVIEW": ("Mock Interviews", "Interview session scores and rubric reports"),
    "PROJECT": ("GitHub Projects", "Project evaluation reports and cross-question scores"),
    "ROADMAP": ("Learning Roadmap", "Roadmap progress percentage and completed tasks"),
}


class PrivacyPermissionsView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        student = request.user.student_profile
        ensure_default_privacy_rows(student)
        rows = PrivacyPermission.objects.filter(student=student)
        by_type = {r.permission_type: r for r in rows}
        items = []
        for cat in PRIVACY_CATEGORIES:
            r = by_type.get(cat)
            label, desc = CATEGORY_LABELS[cat]
            items.append(
                {
                    "permission_type": cat,
                    "label": label,
                    "description": desc,
                    "granted": bool(r.granted) if r else (cat == "PROFILE"),
                    "granted_at": r.granted_at.isoformat() if r and r.granted_at else None,
                    "revoked_at": r.revoked_at.isoformat() if r and r.revoked_at else None,
                }
            )
        return api_ok(
            {
                "permissions": items,
                "ai_disclosure": (
                    "PlacePilot sends only minimal scrubbed text to the configured AI provider for "
                    "resume analysis (phone/email/address removed), mock interview evaluation, project "
                    "cross-questioning, and short-answer feedback. Eligibility and readiness formulas "
                    "never use AI."
                ),
            }
        )

    def patch(self, request):
        student = request.user.student_profile
        ensure_default_privacy_rows(student)
        updates = request.data.get("permissions")
        if updates is None and "permission_type" in request.data:
            updates = [request.data]
        if not isinstance(updates, list):
            return api_error("Provide permission_type and granted boolean.")

        now = timezone.now()
        changed = []
        for item in updates:
            cat = str(item.get("permission_type", "")).upper()
            if cat not in PRIVACY_CATEGORIES:
                continue
            granted = bool(item.get("granted", False))
            obj, _ = PrivacyPermission.objects.get_or_create(student=student, permission_type=cat)
            before = obj.granted
            obj.granted = granted
            if granted:
                obj.granted_at = now
            else:
                obj.revoked_at = now
            obj.save()
            if before != granted:
                changed.append({"category": cat, "before": before, "after": granted})

        if changed:
            log_audit(
                request.user,
                "PERMISSION_CHANGE",
                "PrivacyPermission",
                student.id,
                f"Updated {len(changed)} privacy toggle(s).",
                after=changed,
                ip_address=get_client_ip(request),
            )
        return self.get(request)


class DataAccessHistoryView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        student = request.user.student_profile
        logs = (
            DataAccessLog.objects.select_related("viewer")
            .filter(student=student)
            .order_by("-timestamp")[:100]
        )
        rows = [
            {
                "id": log.id,
                "viewer_name": log.viewer.full_name,
                "viewer_role": log.viewer.role,
                "category": log.category,
                "timestamp": log.timestamp.isoformat(),
            }
            for log in logs
        ]
        return api_ok({"results": rows})
