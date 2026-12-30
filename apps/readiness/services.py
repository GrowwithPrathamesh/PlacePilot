"""Readiness score aggregation and append-only persistence."""

from decimal import Decimal

from django.db import transaction

from apps.assessments.models import AssessmentAttempt
from apps.core.config_service import get_config
from apps.interviews.models import InterviewSession
from apps.projects.models import ProjectEvaluation
from apps.students.models import StudentProfile

from .calculator import DEFAULT_WEIGHTS, band, calculate_readiness
from .models import ReadinessRecord


def _get_weights() -> dict[str, Decimal]:
    cfg = get_config("readiness_weights", None)
    if isinstance(cfg, dict) and set(cfg.keys()) == {"technical", "aptitude", "projects", "interview"}:
        try:
            weights = {k: Decimal(str(v)) for k, v in cfg.items()}
            if sum(weights.values()) == Decimal("1"):
                return weights
        except Exception:
            pass
    return dict(DEFAULT_WEIGHTS)


def compute_category_sources(student: StudentProfile) -> tuple[dict[str, float | None], dict]:
    """Aggregate latest valid evidence IDs and mean scores per readiness category."""
    # Technical: mean of latest valid attempt per distinct topic among TECHNICAL/COMPANY/SKILL_QUIZ
    tech_attempts = list(
        AssessmentAttempt.objects.select_related("assessment")
        .filter(
            student=student,
            status__in=("SUBMITTED", "AUTO_SUBMITTED"),
            is_valid_for_readiness=True,
            assessment__category__in=("TECHNICAL", "COMPANY", "SKILL_QUIZ"),
        )
        .order_by("-submitted_at")
    )
    latest_tech_by_topic = {}
    for att in tech_attempts:
        key = att.assessment.topic or att.assessment.title
        if key not in latest_tech_by_topic:
            latest_tech_by_topic[key] = att

    tech_score = None
    tech_ids = []
    if latest_tech_by_topic:
        tech_vals = [float(a.score_percentage) for a in latest_tech_by_topic.values()]
        tech_score = round(sum(tech_vals) / len(tech_vals), 2)
        tech_ids = [str(a.id) for a in latest_tech_by_topic.values()]

    # Aptitude: mean of latest valid attempt per distinct topic among APTITUDE
    apt_attempts = list(
        AssessmentAttempt.objects.select_related("assessment")
        .filter(
            student=student,
            status__in=("SUBMITTED", "AUTO_SUBMITTED"),
            is_valid_for_readiness=True,
            assessment__category="APTITUDE",
        )
        .order_by("-submitted_at")
    )
    latest_apt_by_topic = {}
    for att in apt_attempts:
        key = att.assessment.topic or att.assessment.title
        if key not in latest_apt_by_topic:
            latest_apt_by_topic[key] = att

    apt_score = None
    apt_ids = []
    if latest_apt_by_topic:
        apt_vals = [float(a.score_percentage) for a in latest_apt_by_topic.values()]
        apt_score = round(sum(apt_vals) / len(apt_vals), 2)
        apt_ids = [str(a.id) for a in latest_apt_by_topic.values()]

    # Projects: latest evaluation overall_score
    proj_eval = (
        ProjectEvaluation.objects.select_related("submission")
        .filter(submission__student=student)
        .order_by("-created_at")
        .first()
    )
    proj_score = float(proj_eval.overall_score) if proj_eval else None
    proj_ids = [str(proj_eval.submission_id)] if proj_eval else []

    # Interview: mean of last 3 COMPLETED sessions
    interviews = list(
        InterviewSession.objects.filter(
            student=student,
            status="COMPLETED",
            overall_score__isnull=False,
        ).order_by("-completed_at")[:3]
    )
    int_score = None
    int_ids = []
    if interviews:
        int_score = round(sum(float(s.overall_score) for s in interviews) / len(interviews), 2)
        int_ids = [str(s.id) for s in interviews]

    scores = {
        "technical": tech_score,
        "aptitude": apt_score,
        "projects": proj_score,
        "interview": int_score,
    }
    sources = {
        "technical_attempt_ids": tech_ids,
        "aptitude_attempt_ids": apt_ids,
        "project_submission_ids": proj_ids,
        "interview_session_ids": int_ids,
    }
    return scores, sources


@transaction.atomic
def recalculate_and_save_readiness(student: StudentProfile) -> ReadinessRecord:
    weights = _get_weights()
    scores, sources = compute_category_sources(student)
    result = calculate_readiness(scores, weights=weights)
    score_val = Decimal(str(result["score"])) if result["score"] is not None else None
    weights_json = {k: float(v) for k, v in weights.items()}

    return ReadinessRecord.objects.create(
        student=student,
        overall_score=score_val,
        technical_score=Decimal(str(scores["technical"])) if scores["technical"] is not None else None,
        aptitude_score=Decimal(str(scores["aptitude"])) if scores["aptitude"] is not None else None,
        project_score=Decimal(str(scores["projects"])) if scores["projects"] is not None else None,
        interview_score=Decimal(str(scores["interview"])) if scores["interview"] is not None else None,
        weights=weights_json,
        is_complete=bool(result["is_complete"]),
        missing_categories=result["missing"],
        sources=sources,
    )


def serialize_readiness_record(rec: ReadinessRecord) -> dict:
    display = None
    band_name = "No evidence yet"
    if rec.overall_score is not None:
        from decimal import ROUND_HALF_UP

        display = int(Decimal(str(rec.overall_score)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        band_name = band(display)
    available_count = 4 - len(rec.missing_categories or [])
    return {
        "id": rec.id,
        "overall_score": float(rec.overall_score) if rec.overall_score is not None else None,
        "display_score": display,
        "band": band_name,
        "technical_score": float(rec.technical_score) if rec.technical_score is not None else None,
        "aptitude_score": float(rec.aptitude_score) if rec.aptitude_score is not None else None,
        "project_score": float(rec.project_score) if rec.project_score is not None else None,
        "interview_score": float(rec.interview_score) if rec.interview_score is not None else None,
        "weights": rec.weights,
        "is_complete": rec.is_complete,
        "is_provisional": (not rec.is_complete) and (rec.overall_score is not None),
        "available_categories_count": available_count,
        "missing_categories": rec.missing_categories or [],
        "sources": rec.sources or {},
        "calculated_at": rec.calculated_at.isoformat(),
        "disclaimer": "This score shows preparation level. It does not guarantee placement.",
    }
