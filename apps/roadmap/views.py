"""Learning roadmap DRF views."""

import math

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.views import APIView

from apps.accounts.permissions import IsStudent
from apps.core.responses import api_error, api_ok

from .models import Roadmap, RoadmapTask
from .services import generate_roadmap, recompute_roadmap_counts


def _serialize_roadmap(roadmap: Roadmap, hours_per_week: int = 10) -> dict:
    phases_out = []
    total_hours = 0.0
    for phase in roadmap.phases.prefetch_related("tasks__skill").order_by("sequence_number"):
        tasks_out = []
        for t in sorted(phase.tasks.all(), key=lambda task: task.id):
            hrs = float(t.estimated_hours)
            total_hours += hrs
            tasks_out.append(
                {
                    "id": t.id,
                    "skill_id": t.skill_id,
                    "skill_name": t.skill.name if t.skill else None,
                    "title": t.title,
                    "description": t.description,
                    "learning_objectives": t.learning_objectives,
                    "resource_url": t.resource_url,
                    "priority": t.priority,
                    "estimated_hours": hrs,
                    "status": t.status,
                    "carried_from_id": t.carried_from_id,
                    "completed_at": t.completed_at.isoformat() if t.completed_at else None,
                }
            )
        phases_out.append(
            {
                "id": phase.id,
                "title": phase.title,
                "sequence_number": phase.sequence_number,
                "estimated_hours": float(phase.estimated_hours),
                "tasks": tasks_out,
            }
        )
    hpw = max(1, int(hours_per_week or 10))
    return {
        "id": str(roadmap.id),
        "job_role_id": roadmap.job_role_id,
        "job_role_title": roadmap.job_role.title,
        "version": roadmap.version,
        "status": roadmap.status,
        "total_tasks": roadmap.total_tasks,
        "completed_tasks": roadmap.completed_tasks,
        "progress_percentage": float(roadmap.progress_percentage),
        "total_hours": round(total_hours, 1),
        "hours_per_week": hpw,
        "estimated_weeks": math.ceil(total_hours / hpw) if total_hours > 0 else 0,
        "generated_at": roadmap.generated_at.isoformat(),
        "phases": phases_out,
    }


class RoadmapListView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        sp = request.user.student_profile
        roadmaps = Roadmap.objects.select_related("job_role").filter(student=sp).order_by("-generated_at")
        return api_ok({"results": [_serialize_roadmap(r, sp.hours_per_week) for r in roadmaps]})


class RoadmapGenerateView(APIView):
    permission_classes = [IsStudent]

    def post(self, request):
        sp = request.user.student_profile
        try:
            roadmap = generate_roadmap(sp, regenerate=False)
        except ValueError as exc:
            return api_error(str(exc))
        return api_ok({"roadmap": _serialize_roadmap(roadmap, sp.hours_per_week)}, "Roadmap ready.")


class RoadmapRegenerateView(APIView):
    permission_classes = [IsStudent]

    def post(self, request):
        sp = request.user.student_profile
        try:
            roadmap = generate_roadmap(sp, regenerate=True)
        except ValueError as exc:
            return api_error(str(exc))
        return api_ok(
            {"roadmap": _serialize_roadmap(roadmap, sp.hours_per_week)},
            "Roadmap regenerated. Completed tasks were preserved.",
            status_code=status.HTTP_201_CREATED,
        )


class RoadmapProgressView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        sp = request.user.student_profile
        roadmap = Roadmap.objects.filter(student=sp, status="ACTIVE").order_by("-generated_at").first()
        if not roadmap:
            return api_ok({"has_roadmap": False, "progress_percentage": 0, "completed_tasks": 0, "total_tasks": 0})
        return api_ok(
            {
                "has_roadmap": True,
                "id": str(roadmap.id),
                "version": roadmap.version,
                "progress_percentage": float(roadmap.progress_percentage),
                "completed_tasks": roadmap.completed_tasks,
                "total_tasks": roadmap.total_tasks,
            }
        )


class RoadmapDetailView(APIView):
    permission_classes = [IsStudent]

    def get(self, request, pk):
        sp = request.user.student_profile
        roadmap = get_object_or_404(Roadmap.objects.select_related("job_role"), pk=pk, student=sp)
        return api_ok({"roadmap": _serialize_roadmap(roadmap, sp.hours_per_week)})


class RoadmapTaskUpdateView(APIView):
    permission_classes = [IsStudent]

    def patch(self, request, pk):
        sp = request.user.student_profile
        task = get_object_or_404(RoadmapTask.objects.select_related("phase__roadmap"), pk=pk, phase__roadmap__student=sp)
        new_status = str((request.data or {}).get("status", "")).upper()
        valid = {"NOT_STARTED", "IN_PROGRESS", "COMPLETED", "NEEDS_IMPROVEMENT", "SKIPPED"}
        if new_status not in valid:
            return api_error("Invalid task status.")
        task.status = new_status
        task.completed_at = timezone.now() if new_status == "COMPLETED" else None
        task.save(update_fields=["status", "completed_at"])
        roadmap = recompute_roadmap_counts(task.phase.roadmap)
        return api_ok(
            {
                "task_id": task.id,
                "status": task.status,
                "roadmap_progress": float(roadmap.progress_percentage),
                "completed_tasks": roadmap.completed_tasks,
                "total_tasks": roadmap.total_tasks,
            },
            "Task updated.",
        )
