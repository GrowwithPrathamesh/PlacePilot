"""Assessments, timed runner, server-side deadline, autosave, and evaluation views."""

import random
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.views import APIView

from ai_services.client import run_ai_task
from apps.accounts.permissions import IsStudent
from apps.core.responses import api_error, api_ok
from apps.readiness.services import recalculate_and_save_readiness
from apps.skills.services import run_skill_gap_analysis, update_assessed_skills_from_evidence
from apps.training.analytics_engine import recommend_difficulty

from .evaluator import evaluate_mcq_multiple, evaluate_mcq_single
from .models import Assessment, AssessmentAttempt, Question, StudentAnswer

GRACE_SECONDS = 5
READINESS_COOLDOWN_HOURS = 24


def _question_public(q: Question) -> dict:
    """Serialize question WITHOUT exposing is_correct or explanation."""
    return {
        "id": q.id,
        "question_text": q.question_text,
        "question_type": q.question_type,
        "topic": q.topic,
        "difficulty": q.difficulty,
        "marks": float(q.marks),
        "options": [{"id": o.id, "option_text": o.option_text} for o in q.options.all()],
    }


@transaction.atomic
def _finalize_attempt(attempt: AssessmentAttempt, auto: bool = False) -> AssessmentAttempt:
    if attempt.status in ("SUBMITTED", "AUTO_SUBMITTED"):
        return attempt

    assessment = attempt.assessment
    questions = list(assessment.questions.prefetch_related("options", "skill_links"))
    ans_map = {a.question_id: a for a in StudentAnswer.objects.filter(attempt=attempt)}

    total_marks = Decimal("0")
    raw_score_sum = Decimal("0")
    correct_count = 0
    answered_count = 0
    skill_stats: dict[int, list[int]] = {}  # skill_id -> [correct, asked]

    for q in questions:
        total_marks += Decimal(str(q.marks))
        ans = ans_map.get(q.id)
        if not ans:
            ans = StudentAnswer.objects.create(attempt=attempt, question=q, selected_option_ids=[], text_answer="")

        q_score = Decimal("0")
        is_correct = None

        if q.question_type == "MCQ_SINGLE":
            correct_ids = {o.id for o in q.options.all() if o.is_correct}
            selected = list(ans.selected_option_ids or [])
            if selected:
                answered_count += 1
            pts, ic = evaluate_mcq_single(correct_ids, selected, q.marks, assessment.negative_marking)
            q_score = Decimal(str(pts))
            is_correct = ic
        elif q.question_type == "MCQ_MULTIPLE":
            correct_ids = {o.id for o in q.options.all() if o.is_correct}
            selected = list(ans.selected_option_ids or [])
            if selected:
                answered_count += 1
            pts, ic = evaluate_mcq_multiple(correct_ids, selected, q.marks, assessment.negative_marking)
            q_score = Decimal(str(pts))
            is_correct = ic
        else:
            # SHORT_ANSWER / CODING (explanation-only; code is NEVER executed — BR-18)
            txt = (ans.text_answer or "").strip()
            if txt:
                answered_count += 1
                ai_res = run_ai_task(
                    "short_answer_eval",
                    {
                        "question_text": q.question_text,
                        "expected_answer": q.expected_answer or q.explanation,
                        "student_answer": txt,
                    },
                    user=attempt.student.user,
                )
                ratio = float((ai_res.get("data") or {}).get("score_ratio", 0.0))
                fb = str((ai_res.get("data") or {}).get("feedback", ""))
                q_score = (Decimal(str(q.marks)) * Decimal(str(ratio))).quantize(Decimal("0.01"))
                is_correct = ratio >= 0.6
                ans.feedback = f"{fb} (AI explanation review — code was not executed.)"
            else:
                ans.feedback = "Unanswered."

        ans.evaluated_score = q_score
        ans.is_correct = is_correct
        ans.save(update_fields=["evaluated_score", "is_correct", "feedback"])

        raw_score_sum += q_score
        if is_correct is True:
            correct_count += 1

        for qs in q.skill_links.all():
            entry = skill_stats.setdefault(qs.skill_id, [0, 0])
            entry[1] += 1
            if is_correct is True:
                entry[0] += 1

    total_score = max(Decimal("0"), raw_score_sum)
    total_q = len(questions)
    score_pct = float((total_score / total_marks) * 100) if total_marks > 0 else 0.0
    acc_pct = (correct_count / total_q) * 100.0 if total_q > 0 else 0.0

    now = timezone.now()
    # Anti-gaming readiness validity check
    answered_ratio = (answered_count / total_q) if total_q > 0 else 0.0
    recent_valid = AssessmentAttempt.objects.filter(
        student=attempt.student,
        assessment=assessment,
        status__in=("SUBMITTED", "AUTO_SUBMITTED"),
        is_valid_for_readiness=True,
        submitted_at__gte=now - timedelta(hours=READINESS_COOLDOWN_HOURS),
    ).exclude(id=attempt.id).exists()
    is_valid = (answered_ratio >= 0.70) and (not recent_valid)

    attempt.status = "AUTO_SUBMITTED" if auto else "SUBMITTED"
    attempt.submitted_at = now
    attempt.time_taken_seconds = max(0, int((now - attempt.started_at).total_seconds()))
    attempt.total_score = total_score.quantize(Decimal("0.01"))
    attempt.score_percentage = Decimal(str(round(score_pct, 2)))
    attempt.accuracy_percentage = Decimal(str(round(acc_pct, 2)))
    attempt.is_valid_for_readiness = is_valid
    attempt.save()

    # Update assessed skill levels & refresh skill gap + readiness
    if skill_stats:
        update_assessed_skills_from_evidence(
            attempt.student,
            {sid: (vals[0], vals[1]) for sid, vals in skill_stats.items()},
        )
        if attempt.student.target_role:
            run_skill_gap_analysis(attempt.student, attempt.student.target_role, trigger="ASSESSMENT")
    recalculate_and_save_readiness(attempt.student)
    return attempt


class AssessmentListView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        category = (request.query_params.get("category") or "").strip().upper()
        qs = Assessment.objects.filter(is_published=True).select_related("job_role", "company").order_by("category", "title")
        if category:
            qs = qs.filter(category=category)
        rows = []
        for a in qs:
            rows.append(
                {
                    "id": str(a.id),
                    "title": a.title,
                    "description": a.description,
                    "category": a.category,
                    "topic": a.topic,
                    "difficulty": a.difficulty,
                    "duration_minutes": a.duration_minutes,
                    "total_marks": a.total_marks,
                    "negative_marking": float(a.negative_marking),
                    "question_count": a.questions.count(),
                    "job_role_title": a.job_role.title if a.job_role else None,
                    "company_name": a.company.name if a.company else None,
                    "company_disclaimer": "Practice set based on the typical pattern - not official company questions." if a.company else None,
                    "is_demo": a.is_demo,
                }
            )
        return api_ok({"results": rows})


class AssessmentHistoryView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        sp = request.user.student_profile
        attempts = (
            AssessmentAttempt.objects.select_related("assessment", "assessment__company")
            .filter(student=sp)
            .order_by("-started_at")[:50]
        )
        rows = [
            {
                "id": str(a.id),
                "assessment_id": str(a.assessment_id),
                "title": a.assessment.title,
                "category": a.assessment.category,
                "topic": a.assessment.topic,
                "status": a.status,
                "total_score": float(a.total_score),
                "total_marks": a.assessment.total_marks,
                "score_percentage": float(a.score_percentage),
                "accuracy_percentage": float(a.accuracy_percentage),
                "is_valid_for_readiness": a.is_valid_for_readiness,
                "recommendation": recommend_difficulty(float(a.accuracy_percentage)) if a.status in ("SUBMITTED", "AUTO_SUBMITTED") else None,
                "started_at": a.started_at.isoformat(),
                "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
            }
            for a in attempts
        ]
        return api_ok({"results": rows})


class AssessmentDetailView(APIView):
    permission_classes = [IsStudent]

    def get(self, request, pk):
        a = get_object_or_404(Assessment.objects.select_related("job_role", "company"), pk=pk, is_published=True)
        return api_ok(
            {
                "id": str(a.id),
                "title": a.title,
                "description": a.description,
                "category": a.category,
                "topic": a.topic,
                "difficulty": a.difficulty,
                "duration_minutes": a.duration_minutes,
                "total_marks": a.total_marks,
                "negative_marking": float(a.negative_marking),
                "question_count": a.questions.count(),
                "company_name": a.company.name if a.company else None,
                "company_disclaimer": "Practice set based on the typical pattern - not official company questions." if a.company else None,
                "is_demo": a.is_demo,
            }
        )


class AssessmentStartView(APIView):
    permission_classes = [IsStudent]

    def post(self, request, pk):
        sp = request.user.student_profile
        assessment = get_object_or_404(Assessment.objects.select_related("company"), pk=pk, is_published=True)
        now = timezone.now()

        # Check for existing in-progress attempt (resume if still within deadline, else lazy auto-submit)
        existing = AssessmentAttempt.objects.filter(student=sp, assessment=assessment, status="IN_PROGRESS").first()
        if existing:
            if now > existing.deadline_at + timedelta(seconds=GRACE_SECONDS):
                _finalize_attempt(existing, auto=True)
            else:
                questions = list(assessment.questions.prefetch_related("options").order_by("id"))
                saved = {
                    a.question_id: {"selected_option_ids": a.selected_option_ids, "text_answer": a.text_answer}
                    for a in StudentAnswer.objects.filter(attempt=existing)
                }
                return api_ok(
                    {
                        "attempt_id": str(existing.id),
                        "resumed": True,
                        "server_now": now.isoformat(),
                        "deadline_at": existing.deadline_at.isoformat(),
                        "assessment_title": assessment.title,
                        "company_disclaimer": "Practice set based on the typical pattern - not official company questions." if assessment.company else None,
                        "questions": [_question_public(q) for q in questions],
                        "saved_answers": saved,
                    }
                )

        deadline = now + timedelta(minutes=assessment.duration_minutes)
        attempt = AssessmentAttempt.objects.create(
            student=sp,
            assessment=assessment,
            status="IN_PROGRESS",
            started_at=now,
            deadline_at=deadline,
        )
        questions = list(assessment.questions.prefetch_related("options"))
        random.shuffle(questions)
        return api_ok(
            {
                "attempt_id": str(attempt.id),
                "resumed": False,
                "server_now": now.isoformat(),
                "deadline_at": deadline.isoformat(),
                "assessment_title": assessment.title,
                "company_disclaimer": "Practice set based on the typical pattern - not official company questions." if assessment.company else None,
                "questions": [_question_public(q) for q in questions],
                "saved_answers": {},
            },
            "Attempt started.",
            status_code=status.HTTP_201_CREATED,
        )


class AttemptSaveView(APIView):
    permission_classes = [IsStudent]

    def post(self, request, pk):
        sp = request.user.student_profile
        attempt = get_object_or_404(AssessmentAttempt, pk=pk, student=sp)
        if attempt.status != "IN_PROGRESS":
            return api_error("Attempt has already been submitted.", status_code=status.HTTP_409_CONFLICT)

        now = timezone.now()
        if now > attempt.deadline_at + timedelta(seconds=GRACE_SECONDS):
            _finalize_attempt(attempt, auto=True)
            return api_error("Deadline passed. Attempt was automatically submitted.", status_code=status.HTTP_409_CONFLICT)

        answers = (request.data or {}).get("answers", [])
        if not isinstance(answers, list):
            return api_error("answers must be a list.")

        valid_qids = set(attempt.assessment.questions.values_list("id", flat=True))
        saved_count = 0
        for item in answers:
            qid = item.get("question_id")
            if qid not in valid_qids:
                continue
            sel_ids = item.get("selected_option_ids", [])
            if not isinstance(sel_ids, list):
                sel_ids = []
            text_ans = str(item.get("text_answer", "") or "")
            StudentAnswer.objects.update_or_create(
                attempt=attempt,
                question_id=qid,
                defaults={"selected_option_ids": [int(x) for x in sel_ids if str(x).isdigit()], "text_answer": text_ans},
            )
            saved_count += 1
        return api_ok({"saved": saved_count, "server_now": now.isoformat()}, "Answers saved.")


class AttemptSubmitView(APIView):
    permission_classes = [IsStudent]

    def post(self, request, pk):
        sp = request.user.student_profile
        attempt = get_object_or_404(AssessmentAttempt.objects.select_related("assessment"), pk=pk, student=sp)
        if attempt.status in ("SUBMITTED", "AUTO_SUBMITTED"):
            return api_error("Attempt already submitted.", status_code=status.HTTP_409_CONFLICT)

        # Save any final answers passed in the submit payload (within grace period)
        now = timezone.now()
        is_late = now > attempt.deadline_at + timedelta(seconds=GRACE_SECONDS)
        if not is_late and isinstance((request.data or {}).get("answers"), list):
            valid_qids = set(attempt.assessment.questions.values_list("id", flat=True))
            for item in request.data["answers"]:
                qid = item.get("question_id")
                if qid not in valid_qids:
                    continue
                sel_ids = item.get("selected_option_ids", [])
                StudentAnswer.objects.update_or_create(
                    attempt=attempt,
                    question_id=qid,
                    defaults={
                        "selected_option_ids": [int(x) for x in sel_ids if str(x).isdigit()] if isinstance(sel_ids, list) else [],
                        "text_answer": str(item.get("text_answer", "") or ""),
                    },
                )

        _finalize_attempt(attempt, auto=is_late)
        return api_ok(
            {
                "attempt_id": str(attempt.id),
                "status": attempt.status,
                "total_score": float(attempt.total_score),
                "score_percentage": float(attempt.score_percentage),
                "accuracy_percentage": float(attempt.accuracy_percentage),
                "is_valid_for_readiness": attempt.is_valid_for_readiness,
                "recommendation": recommend_difficulty(float(attempt.accuracy_percentage)),
            },
            "Attempt evaluated.",
        )


class AttemptResultView(APIView):
    permission_classes = [IsStudent]

    def get(self, request, pk):
        sp = request.user.student_profile
        attempt = get_object_or_404(
            AssessmentAttempt.objects.select_related("assessment", "assessment__company"),
            pk=pk,
            student=sp,
        )
        if attempt.status == "IN_PROGRESS":
            if timezone.now() > attempt.deadline_at + timedelta(seconds=GRACE_SECONDS):
                _finalize_attempt(attempt, auto=True)
            else:
                return api_error("Attempt is still in progress.", status_code=status.HTTP_409_CONFLICT)

        answers_qs = (
            StudentAnswer.objects.select_related("question")
            .prefetch_related("question__options")
            .filter(attempt=attempt)
            .order_by("question_id")
        )
        topic_stats: dict[str, dict] = {}
        answers_out = []
        correct_count = 0
        for a in answers_qs:
            q = a.question
            ts = topic_stats.setdefault(q.topic or "General", {"topic": q.topic or "General", "total": 0, "correct": 0})
            ts["total"] += 1
            if a.is_correct:
                ts["correct"] += 1
                correct_count += 1
            answers_out.append(
                {
                    "question_id": q.id,
                    "question_text": q.question_text,
                    "question_type": q.question_type,
                    "topic": q.topic,
                    "marks": float(q.marks),
                    "selected_option_ids": a.selected_option_ids or [],
                    "text_answer": a.text_answer,
                    "evaluated_score": float(a.evaluated_score) if a.evaluated_score is not None else 0.0,
                    "is_correct": a.is_correct,
                    "explanation": q.explanation,
                    "feedback": a.feedback,
                    "options": [
                        {"id": o.id, "option_text": o.option_text, "is_correct": o.is_correct}
                        for o in q.options.all()
                    ],
                }
            )

        topic_perf = [
            {
                "topic": t["topic"],
                "correct": t["correct"],
                "total": t["total"],
                "accuracy": round((t["correct"] / t["total"]) * 100, 1) if t["total"] else 0.0,
            }
            for t in topic_stats.values()
        ]
        return api_ok(
            {
                "attempt_id": str(attempt.id),
                "assessment_title": attempt.assessment.title,
                "category": attempt.assessment.category,
                "status": attempt.status,
                "company_disclaimer": "Practice set based on the typical pattern - not official company questions." if attempt.assessment.company else None,
                "total_questions": len(answers_out),
                "correct_count": correct_count,
                "total_score": float(attempt.total_score),
                "total_marks": attempt.assessment.total_marks,
                "score_percentage": float(attempt.score_percentage),
                "accuracy_percentage": float(attempt.accuracy_percentage),
                "is_valid_for_readiness": attempt.is_valid_for_readiness,
                "time_taken_seconds": attempt.time_taken_seconds,
                "recommendation": recommend_difficulty(float(attempt.accuracy_percentage)),
                "topic_performance": topic_perf,
                "answers": answers_out,
            }
        )
