"""Skill gap run persistence and student skill evidence updates."""

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.core.config_service import get_config
from apps.students.models import StudentProfile

from .gap_engine import effective_level, gap_class, level_from_accuracy, priority, skill_gap
from .models import JobRole, RoleSkill, SkillGapRecord, SkillGapRun, StudentSkill


def _load_gap_thresholds() -> tuple[float, float, int, int]:
    gap_cfg = get_config("gap_thresholds", {"high": 6.0, "medium": 3.0})
    min_q = int(get_config("min_questions_for_level", 5))
    unverified_cap = int(get_config("unverified_cap", 2))
    return float(gap_cfg.get("high", 6.0)), float(gap_cfg.get("medium", 3.0)), min_q, unverified_cap


@transaction.atomic
def run_skill_gap_analysis(student: StudentProfile, job_role: JobRole | None = None, trigger: str = "MANUAL") -> SkillGapRun | None:
    """Create an append-only SkillGapRun + SkillGapRecord rows for the student's role."""
    role = job_role or student.target_role
    if not role:
        return None

    high_t, med_t, _min_q, unverified_cap = _load_gap_thresholds()
    role_skills = list(
        RoleSkill.objects.select_related("skill").filter(job_role=role, skill__is_active=True)
    )
    existing_map = {
        ss.skill_id: ss
        for ss in StudentSkill.objects.filter(student=student, skill_id__in=[rs.skill_id for rs in role_skills])
    }

    run = SkillGapRun.objects.create(student=student, job_role=role, trigger=trigger)
    records = []
    for rs in role_skills:
        ss = existing_map.get(rs.skill_id)
        self_lvl = ss.self_reported_level if ss else None
        assessed_lvl = ss.assessed_level if ss else None
        eff, _status = effective_level(self_lvl, assessed_lvl, unverified_cap=unverified_cap)
        if ss and (ss.effective_level != eff or ss.evidence_status != _status):
            ss.effective_level = eff
            ss.evidence_status = _status
            ss.save(update_fields=["effective_level", "evidence_status", "updated_at"])

        g = skill_gap(rs.required_level, eff)
        g_cls = gap_class(g)
        p_score, p_label = priority(g, rs.importance, rs.is_mandatory, high=high_t, medium=med_t)
        records.append(
            SkillGapRecord(
                run=run,
                skill=rs.skill,
                required_level=rs.required_level,
                effective_level=eff,
                gap=g,
                gap_class=g_cls,
                priority_score=Decimal(str(round(p_score, 2))) if p_score is not None else None,
                priority=p_label,
            )
        )
    SkillGapRecord.objects.bulk_create(records)
    return run


@transaction.atomic
def update_assessed_skills_from_evidence(student: StudentProfile, skill_stats: dict[int, tuple[int, int]]) -> None:
    """Update StudentSkill assessed_level from {skill_id: (correct_count, asked_count)}."""
    _high_t, _med_t, min_q, unverified_cap = _load_gap_thresholds()
    now = timezone.now()
    for skill_id, (correct, asked) in skill_stats.items():
        if asked <= 0:
            continue
        ss, _created = StudentSkill.objects.get_or_create(student=student, skill_id=skill_id)
        # Accumulate evidence? Use current attempt stats if >= previous or combine cleanly
        total_asked = asked
        accuracy = (correct / total_asked) * 100.0
        lvl = level_from_accuracy(accuracy, total_asked, min_questions=min_q)
        if lvl is not None:
            ss.assessed_level = lvl
            ss.assessed_question_count = total_asked
            ss.last_assessed_at = now
        elif ss.assessed_level is None:
            ss.assessed_question_count = max(ss.assessed_question_count, total_asked)
        eff, status = effective_level(ss.self_reported_level, ss.assessed_level, unverified_cap=unverified_cap)
        ss.effective_level = eff
        ss.evidence_status = status
        ss.save()
