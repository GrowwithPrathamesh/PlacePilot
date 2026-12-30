"""AI Mock Interview DRF views with backend rubric scoring."""

from decimal import Decimal

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.views import APIView

from ai_services.client import AIUnavailableError, run_ai_task
from apps.accounts.permissions import IsStudent
from apps.companies.models import Company
from apps.core.responses import api_error, api_ok
from apps.readiness.services import recalculate_and_save_readiness

from .evaluator import INTERVIEW_RUBRICS, rubric_score
from .models import InterviewQuestion, InterviewReport, InterviewResponse, InterviewSession


def _serialize_question(q: InterviewQuestion) -> dict:
    resp = getattr(q, "response", None)
    return {
        "id": q.id,
        "text": q.text,
        "category": q.category,
        "difficulty": q.difficulty,
        "sequence_number": q.sequence_number,
        "is_follow_up": q.is_follow_up,
        "expected_concepts": q.expected_concepts or [],
        "response": (
            {
                "answer_text": resp.answer_text,
                "duration_seconds": resp.duration_seconds,
                "is_skipped": resp.is_skipped,
                "score": float(resp.score) if resp.score is not None else None,
                "components": resp.components,
                "feedback": resp.feedback,
                "strengths": resp.strengths or [],
                "weaknesses": resp.weaknesses or [],
                "suggested_answer": resp.suggested_answer,
                "evaluation_status": resp.evaluation_status,
                "ai_source": resp.ai_source,
            }
            if resp
            else None
        ),
    }


def _serialize_session(s: InterviewSession, include_questions: bool = False) -> dict:
    data = {
        "id": str(s.id),
        "interview_type": s.interview_type,
        "job_role_title": s.job_role.title if s.job_role else None,
        "company_name": s.company.name if s.company else None,
        "difficulty": s.difficulty,
        "mode": s.mode,
        "planned_questions": s.planned_questions,
        "status": s.status,
        "overall_score": float(s.overall_score) if s.overall_score is not None else None,
        "started_at": s.started_at.isoformat(),
        "completed_at": s.completed_at.isoformat() if s.completed_at else None,
        "rubric_weights": INTERVIEW_RUBRICS.get(s.interview_type, {}),
        "disclaimer": "AI-generated feedback — verify important points. Spoken confidence/accent is not scored from text.",
    }
    if include_questions:
        data["questions"] = [_serialize_question(q) for q in s.questions.select_related("response").order_by("sequence_number")]
    report = getattr(s, "report", None)
    if report:
        data["report"] = {
            "overall_score": float(report.overall_score),
            "scores": report.scores or {},
            "strengths": report.strengths or [],
            "weaknesses": report.weaknesses or [],
            "recommendations": report.recommendations or [],
            "generated_at": report.created_at.isoformat(),
        }
    return data


def _generate_next_question(session: InterviewSession, sequence_number: int) -> InterviewQuestion:
    prev_texts = list(session.questions.values_list("text", flat=True))
    ai_res = run_ai_task(
        "interview_question",
        {
            "interview_type": session.interview_type,
            "job_role": session.job_role.title if session.job_role else "Software Engineer",
            "company_name": session.company.name if session.company else "General Campus Placement",
            "difficulty": session.difficulty,
            "previous_questions": "\n".join(prev_texts) if prev_texts else "None yet",
        },
        user=session.student.user,
    )
    qd = ai_res["data"]
    return InterviewQuestion.objects.create(
        session=session,
        text=qd["question"],
        category=qd.get("category", "General"),
        difficulty=session.difficulty,
        expected_concepts=qd.get("expected_concepts", []),
        sequence_number=sequence_number,
        is_follow_up=False,
    )


class InterviewListView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        sp = request.user.student_profile
        sessions = InterviewSession.objects.select_related("job_role", "company", "report").filter(student=sp).order_by("-started_at")[:50]
        return api_ok({"results": [_serialize_session(s) for s in sessions]})


class InterviewStartView(APIView):
    permission_classes = [IsStudent]

    def post(self, request):
        sp = request.user.student_profile
        data = request.data or {}
        interview_type = str(data.get("interview_type", "TECHNICAL")).upper()
        if interview_type not in ("TECHNICAL", "HR", "APTITUDE"):
            return api_error("Invalid interview type.")
        difficulty = str(data.get("difficulty", "MEDIUM")).upper()
        if difficulty not in ("EASY", "MEDIUM", "HARD"):
            difficulty = "MEDIUM"
        mode = str(data.get("mode", "TEXT")).upper()
        if mode not in ("TEXT", "VOICE"):
            mode = "TEXT"
        try:
            planned = max(3, min(10, int(data.get("planned_questions", 5))))
        except (TypeError, ValueError):
            planned = 5
        company_id = data.get("company_id")
        company = Company.objects.filter(id=company_id).first() if company_id else None
        if not sp.target_role_id:
            return api_error("Choose your target role first (Profile -> Career tab). Interview questions are made for your role.")

        session = InterviewSession.objects.create(
            student=sp,
            interview_type=interview_type,
            job_role=sp.target_role,
            company=company,
            difficulty=difficulty,
            mode=mode,
            planned_questions=planned,
            status="IN_PROGRESS",
        )
        first_q = _generate_next_question(session, 1)
        return api_ok(
            {"session": _serialize_session(session, include_questions=True), "current_question": _serialize_question(first_q)},
            "Mock interview started.",
            status_code=status.HTTP_201_CREATED,
        )


class InterviewDetailView(APIView):
    permission_classes = [IsStudent]

    def get(self, request, pk):
        sp = request.user.student_profile
        session = get_object_or_404(
            InterviewSession.objects.select_related("job_role", "company", "report"),
            pk=pk,
            student=sp,
        )
        return api_ok({"session": _serialize_session(session, include_questions=True)})


class InterviewAnswerView(APIView):
    permission_classes = [IsStudent]

    def post(self, request, pk):
        sp = request.user.student_profile
        session = get_object_or_404(InterviewSession.objects.select_related("job_role", "company"), pk=pk, student=sp)
        if session.status != "IN_PROGRESS":
            return api_error("This interview session has already ended.", status_code=status.HTTP_409_CONFLICT)

        data = request.data or {}
        qid = data.get("question_id")
        question = get_object_or_404(InterviewQuestion, pk=qid, session=session)
        is_skipped = bool(data.get("skip", False))
        answer_text = "" if is_skipped else str(data.get("answer_text", "")).strip()
        try:
            duration = max(0, int(data.get("duration_seconds", 0)))
        except (TypeError, ValueError):
            duration = 0

        resp, _ = InterviewResponse.objects.update_or_create(
            question=question,
            defaults={
                "answer_text": answer_text,
                "duration_seconds": duration,
                "is_skipped": is_skipped,
                "evaluation_status": "PENDING",
            },
        )

        if is_skipped:
            resp.score = Decimal("0.0")
            resp.feedback = "Question skipped (counted as 0)."
            resp.components = {k: 0 for k in INTERVIEW_RUBRICS[session.interview_type]}
            resp.evaluation_status = "DONE"
            resp.ai_source = "rule"
            resp.save()
        elif not answer_text:
            return api_error("Please enter an answer or click Skip.")
        else:
            existing_followups = session.questions.filter(parent_question=question).count()
            allow_followup = (not question.is_follow_up) and existing_followups == 0
            try:
                ai_res = run_ai_task(
                    "interview_evaluate",
                    {
                        "interview_type": session.interview_type,
                        "job_role": session.job_role.title if session.job_role else "Software Engineer",
                        "difficulty": session.difficulty,
                        "question_text": question.text,
                        "expected_concepts": ", ".join(question.expected_concepts or []),
                        "allow_follow_up": "yes" if allow_followup else "no",
                        "answer_text": answer_text,
                    },
                    user=request.user,
                )
            except AIUnavailableError:
                resp.evaluation_status = "FAILED"
                resp.save(update_fields=["evaluation_status"])
                return api_error(
                    "AI service is unavailable. Your answer was saved; you can re-evaluate later.",
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                )

            ev = ai_res["data"]
            final_score = rubric_score(session.interview_type, ev["components"])
            resp.score = Decimal(str(final_score))
            resp.components = ev["components"]
            resp.feedback = ev.get("feedback", "")
            resp.strengths = ev.get("strengths", [])
            resp.weaknesses = ev.get("weaknesses", [])
            resp.suggested_answer = ev.get("suggested_answer", "")
            resp.evaluation_status = "DONE"
            resp.ai_source = ai_res["meta"]["source"]
            resp.save()

            if allow_followup and ev.get("ask_follow_up") and ev.get("follow_up_question"):
                next_seq = session.questions.count() + 1
                fu_q = InterviewQuestion.objects.create(
                    session=session,
                    text=ev["follow_up_question"][:500],
                    category=question.category,
                    difficulty=question.difficulty,
                    expected_concepts=question.expected_concepts or [],
                    sequence_number=next_seq,
                    is_follow_up=True,
                    parent_question=question,
                )
                return api_ok(
                    {
                        "evaluation": _serialize_question(question)["response"],
                        "next_question": _serialize_question(fu_q),
                        "done": False,
                    }
                )

        # Count main (non-follow-up) questions answered
        main_count = session.questions.filter(is_follow_up=False).count()
        next_q = None
        done = main_count >= session.planned_questions
        if not done:
            next_q = _generate_next_question(session, session.questions.count() + 1)

        return api_ok(
            {
                "evaluation": _serialize_question(question)["response"],
                "next_question": _serialize_question(next_q) if next_q else None,
                "done": done,
            }
        )


class InterviewCompleteView(APIView):
    permission_classes = [IsStudent]

    def post(self, request, pk):
        sp = request.user.student_profile
        session = get_object_or_404(InterviewSession, pk=pk, student=sp)
        if session.status == "COMPLETED":
            return api_ok({"session": _serialize_session(session, include_questions=True)}, "Session already completed.")

        early = bool((request.data or {}).get("early", False))
        responses = list(InterviewResponse.objects.filter(question__session=session, evaluation_status="DONE"))
        if early or not responses:
            session.status = "INCOMPLETE"
            session.completed_at = timezone.now()
            session.save(update_fields=["status", "completed_at"])
            return api_ok({"session": _serialize_session(session, include_questions=True)}, "Session ended as incomplete (excluded from readiness).")

        scores = [float(r.score) for r in responses if r.score is not None]
        overall = round(sum(scores) / len(scores), 1) if scores else 0.0

        # Average rubric components strictly matching interview_type
        rubric_keys = list(INTERVIEW_RUBRICS[session.interview_type].keys())
        comp_avg = {}
        for k in rubric_keys:
            vals = [float(r.components[k]) for r in responses if isinstance(r.components, dict) and k in r.components]
            if vals:
                comp_avg[k] = round(sum(vals) / len(vals), 1)

        strengths = []
        weaknesses = []
        for r in responses:
            for s_txt in (r.strengths or []):
                if s_txt not in strengths:
                    strengths.append(s_txt)
            for w_txt in (r.weaknesses or []):
                if w_txt not in weaknesses:
                    weaknesses.append(w_txt)

        recommendations = [
            f"Practice {session.interview_type.title()} questions focusing on your lowest rubric criterion.",
            "Structure answers concisely with definition, mechanism, trade-offs, and an example.",
        ]

        with transaction.atomic():
            session.status = "COMPLETED"
            session.overall_score = Decimal(str(overall))
            session.completed_at = timezone.now()
            session.save(update_fields=["status", "overall_score", "completed_at"])

            InterviewReport.objects.update_or_create(
                session=session,
                defaults={
                    "overall_score": Decimal(str(overall)),
                    "scores": comp_avg,
                    "strengths": strengths[:6],
                    "weaknesses": weaknesses[:6],
                    "recommendations": recommendations,
                },
            )
        recalculate_and_save_readiness(sp)
        return api_ok({"session": _serialize_session(session, include_questions=True)}, "Interview report generated.")


class InterviewReportView(APIView):
    permission_classes = [IsStudent]

    def get(self, request, pk):
        sp = request.user.student_profile
        session = get_object_or_404(
            InterviewSession.objects.select_related("job_role", "company", "report"),
            pk=pk,
            student=sp,
        )
        return api_ok({"session": _serialize_session(session, include_questions=True)})
