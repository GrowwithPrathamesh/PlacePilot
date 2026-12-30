"""Roadmap generation, dependency ordering, progress carry-over, and counts."""

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.skills.models import RoleSkill, SkillDependency, SkillGapRun
from apps.skills.services import run_skill_gap_analysis
from apps.students.models import StudentProfile
from apps.training.analytics_engine import progress_pct

from .generator import order_skills
from .models import Roadmap, RoadmapPhase, RoadmapTask
from .task_templates import get_templates_for_skill


def recompute_roadmap_counts(roadmap: Roadmap) -> Roadmap:
    tasks = RoadmapTask.objects.filter(phase__roadmap=roadmap)
    total = tasks.count()
    completed = tasks.filter(status="COMPLETED").count()
    pct = progress_pct(completed, total)
    roadmap.total_tasks = total
    roadmap.completed_tasks = completed
    roadmap.progress_percentage = Decimal(str(pct))
    roadmap.save(update_fields=["total_tasks", "completed_tasks", "progress_percentage"])
    return roadmap


@transaction.atomic
def generate_roadmap(student: StudentProfile, regenerate: bool = False) -> Roadmap:
    role = student.target_role
    if not role:
        raise ValueError("Please select a target job role before generating a roadmap.")

    existing = Roadmap.objects.filter(student=student, job_role=role, status="ACTIVE").first()
    if existing and not regenerate:
        return existing

    gap_run = (
        SkillGapRun.objects.filter(student=student, job_role=role)
        .order_by("-created_at")
        .first()
    )
    if not gap_run:
        gap_run = run_skill_gap_analysis(student, role, trigger="MANUAL")

    records = list(gap_run.records.select_related("skill")) if gap_run else []
    mandatory_map = {
        rs.skill_id: rs.is_mandatory
        for rs in RoleSkill.objects.filter(job_role=role)
    }

    target_records = [
        r for r in records if (r.gap is not None and r.gap > 0) or (r.gap is None and mandatory_map.get(r.skill_id, False))
    ]
    all_strong = len(target_records) == 0
    if all_strong:
        target_records = records[:6]

    skill_scores = {
        r.skill.name: float(r.priority_score) if r.priority_score is not None else (5.0 if mandatory_map.get(r.skill_id) else 1.0)
        for r in target_records
    }
    skill_obj_map = {r.skill.name: r for r in target_records}

    depends_on: dict[str, list[str]] = {name: [] for name in skill_scores}
    skill_ids = [r.skill_id for r in target_records]
    for dep in SkillDependency.objects.select_related("skill", "prerequisite").filter(
        skill_id__in=skill_ids, prerequisite_id__in=skill_ids
    ):
        if dep.skill.name in depends_on and dep.prerequisite.name in skill_scores:
            depends_on[dep.skill.name].append(dep.prerequisite.name)

    try:
        ordered_names = order_skills(skill_scores, depends_on)
    except ValueError:
        ordered_names = sorted(skill_scores.keys(), key=lambda n: (-skill_scores[n], n))

    # Build carry-over map from previous active roadmap
    carry_map: dict[tuple[int | None, str], RoadmapTask] = {}
    new_version = 1
    if existing:
        new_version = existing.version + 1
        for prev_task in RoadmapTask.objects.filter(phase__roadmap=existing):
            carry_map[(prev_task.skill_id, prev_task.title)] = prev_task
        existing.status = "SUPERSEDED"
        existing.save(update_fields=["status"])

    # Optionally rewrite short descriptions using AI layer (cached)
    ai_descriptions = {}
    try:
        from ai_services.client import run_ai_task

        res = run_ai_task(
            "roadmap_text",
            {"target_role": role.title, "skills": ordered_names},
            user=student.user,
        )
        ai_descriptions = (res.get("data") or {}).get("descriptions") or {}
    except Exception:
        ai_descriptions = {}

    roadmap = Roadmap.objects.create(
        student=student,
        job_role=role,
        version=new_version,
        status="ACTIVE",
    )

    strong_skill_ids = {r.skill_id for r in records if r.gap_class == "STRONG"}

    for seq, skill_name in enumerate(ordered_names, start=1):
        rec = skill_obj_map[skill_name]
        templates = get_templates_for_skill(skill_name, is_strong_advanced=all_strong)
        phase_hours = sum(Decimal(str(t["estimated_hours"])) for t in templates)
        phase = RoadmapPhase.objects.create(
            roadmap=roadmap,
            title=f"{skill_name} Mastery",
            sequence_number=seq,
            estimated_hours=phase_hours,
        )
        priority_label = rec.priority if rec.priority in ("HIGH", "MEDIUM", "LOW") else "MEDIUM"
        custom_intro = ai_descriptions.get(skill_name, "")

        for t in templates:
            prev = carry_map.get((rec.skill_id, t["title"]))
            status = "NOT_STARTED"
            completed_at = None
            if prev:
                if prev.status == "COMPLETED":
                    status = "COMPLETED"
                    completed_at = prev.completed_at or timezone.now()
                elif prev.status in ("IN_PROGRESS", "NEEDS_IMPROVEMENT"):
                    status = prev.status
            elif rec.skill_id in strong_skill_ids and not all_strong:
                status = "SKIPPED"

            desc = t["description"]
            if custom_intro and templates.index(t) == 0:
                desc = f"{custom_intro} {desc}"

            RoadmapTask.objects.create(
                phase=phase,
                skill=rec.skill,
                title=t["title"],
                description=desc,
                learning_objectives=t["learning_objectives"],
                resource_url=t["resource_url"],
                priority=priority_label,
                estimated_hours=Decimal(str(t["estimated_hours"])),
                status=status,
                carried_from=prev,
                completed_at=completed_at,
            )

    # Carry over completed tasks whose skills became strong so they are never deleted (BR-09)
    existing_keys = {(t.skill_id, t.title) for t in RoadmapTask.objects.filter(phase__roadmap=roadmap)}
    extra_tasks = [
        prev for key, prev in carry_map.items() if prev.status == "COMPLETED" and key not in existing_keys
    ]
    if extra_tasks:
        archive_phase = RoadmapPhase.objects.create(
            roadmap=roadmap,
            title="Completed Strengths",
            sequence_number=len(ordered_names) + 1,
            estimated_hours=Decimal("0"),
        )
        for prev in extra_tasks:
            RoadmapTask.objects.create(
                phase=archive_phase,
                skill=prev.skill,
                title=prev.title,
                description=prev.description,
                learning_objectives=prev.learning_objectives,
                resource_url=prev.resource_url,
                priority=prev.priority,
                estimated_hours=prev.estimated_hours,
                status="COMPLETED",
                carried_from=prev,
                completed_at=prev.completed_at or timezone.now(),
            )

    return recompute_roadmap_counts(roadmap)
