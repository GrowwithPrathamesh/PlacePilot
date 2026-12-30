"""Placement readiness score DRF views."""

from rest_framework.views import APIView

from apps.accounts.permissions import IsStudent
from apps.core.responses import api_ok

from .models import ReadinessRecord
from .services import recalculate_and_save_readiness, serialize_readiness_record


class ReadinessCurrentView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        sp = request.user.student_profile
        rec = ReadinessRecord.objects.filter(student=sp).order_by("-calculated_at").first()
        if not rec:
            rec = recalculate_and_save_readiness(sp)
        return api_ok({"readiness": serialize_readiness_record(rec)})


class ReadinessCalculateView(APIView):
    permission_classes = [IsStudent]

    def post(self, request):
        sp = request.user.student_profile
        rec = recalculate_and_save_readiness(sp)
        return api_ok({"readiness": serialize_readiness_record(rec)}, "Readiness score recalculated and saved to history.")


class ReadinessHistoryView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        sp = request.user.student_profile
        recs = ReadinessRecord.objects.filter(student=sp).order_by("-calculated_at")[:40]
        return api_ok({"results": [serialize_readiness_record(r) for r in recs]})


class ReadinessBreakdownView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        sp = request.user.student_profile
        rec = ReadinessRecord.objects.filter(student=sp).order_by("-calculated_at").first()
        if not rec:
            rec = recalculate_and_save_readiness(sp)
        data = serialize_readiness_record(rec)
        breakdown = [
            {"category": "Technical", "key": "technical", "weight": data["weights"].get("technical", 0.30), "score": data["technical_score"], "sources": data["sources"].get("technical_attempt_ids", [])},
            {"category": "Aptitude", "key": "aptitude", "weight": data["weights"].get("aptitude", 0.20), "score": data["aptitude_score"], "sources": data["sources"].get("aptitude_attempt_ids", [])},
            {"category": "Projects", "key": "projects", "weight": data["weights"].get("projects", 0.25), "score": data["project_score"], "sources": data["sources"].get("project_submission_ids", [])},
            {"category": "Interview", "key": "interview", "weight": data["weights"].get("interview", 0.25), "score": data["interview_score"], "sources": data["sources"].get("interview_session_ids", [])},
        ]
        return api_ok({"readiness": data, "breakdown": breakdown})
