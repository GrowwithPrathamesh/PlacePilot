"""Company preparation DRF views."""

from django.shortcuts import get_object_or_404
from rest_framework.views import APIView

from apps.accounts.permissions import IsActiveUser
from apps.assessments.models import Assessment
from apps.core.responses import api_ok
from apps.placements.models import PlacementDrive

from .models import Company


class CompanyListView(APIView):
    permission_classes = [IsActiveUser]

    def get(self, request):
        rows = []
        for c in Company.objects.filter(is_active=True).prefetch_related("job_roles__job_role").order_by("name"):
            rows.append(
                {
                    "id": c.id,
                    "name": c.name,
                    "industry": c.industry,
                    "description": c.description,
                    "website": c.website,
                    "preparation_topics": c.preparation_topics or [],
                    "is_demo": c.is_demo,
                    "practice_sets_count": Assessment.objects.filter(company=c, is_published=True).count(),
                    "active_drives_count": PlacementDrive.objects.filter(company=c, status__in=("PUBLISHED", "REGISTRATION_OPEN")).count(),
                    "roles": [
                        {"job_role_id": cr.job_role_id, "job_title": cr.job_title, "job_role_title": cr.job_role.title}
                        for cr in c.job_roles.all()
                    ],
                }
            )
        return api_ok({"results": rows})


class CompanyDetailView(APIView):
    permission_classes = [IsActiveUser]

    def get(self, request, pk):
        c = get_object_or_404(Company.objects.prefetch_related("job_roles__job_role"), pk=pk, is_active=True)
        sets = [
            {
                "id": str(a.id),
                "title": a.title,
                "category": a.category,
                "topic": a.topic,
                "difficulty": a.difficulty,
                "duration_minutes": a.duration_minutes,
                "question_count": a.questions.count(),
                "disclaimer": "Practice set based on the typical pattern - not official company questions.",
            }
            for a in Assessment.objects.filter(company=c, is_published=True)
        ]
        return api_ok(
            {
                "id": c.id,
                "name": c.name,
                "industry": c.industry,
                "description": c.description,
                "website": c.website,
                "preparation_topics": c.preparation_topics or [],
                "is_demo": c.is_demo,
                "roles": [
                    {"job_role_id": cr.job_role_id, "job_title": cr.job_title, "job_description": cr.job_description}
                    for cr in c.job_roles.all()
                ],
                "practice_sets": sets,
                "disclaimer": "Practice set based on the typical pattern - not official company questions.",
            }
        )


class CompanyDrivesView(APIView):
    permission_classes = [IsActiveUser]

    def get(self, request, pk):
        c = get_object_or_404(Company, pk=pk, is_active=True)
        drives = PlacementDrive.objects.filter(company=c).select_related("job_role").prefetch_related("stages")
        rows = [
            {
                "id": str(d.id),
                "title": d.title,
                "job_role_title": d.job_role.title,
                "status": d.status,
                "drive_date": d.drive_date.isoformat(),
                "application_deadline": d.application_deadline.isoformat(),
                "stages": [s.name for s in d.stages.order_by("sequence_number")],
                "is_demo": d.is_demo,
            }
            for d in drives
        ]
        return api_ok({"results": rows})
