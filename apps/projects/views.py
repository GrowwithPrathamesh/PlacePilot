"""GitHub project submission, grounded cross-questions, and rubric evaluation views."""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.views import APIView

from ai_services.client import AIUnavailableError, run_ai_task
from apps.accounts.permissions import IsStudent
from apps.core.responses import api_error, api_ok
from apps.readiness.services import recalculate_and_save_readiness

from .github_service import (
    GitHubRateLimitError,
    GitHubUpstreamError,
    RepoNotAccessibleError,
    fetch_repository,
    parse_repo_url,
)
from .models import ProjectAnswer, ProjectEvaluation, ProjectQuestion, ProjectSubmission

LIMITATIONS_TEXT = (
    "Evaluation is based on README and up to 15 selected source files fetched via the GitHub REST API. "
    "Repository code is never cloned or executed. This is not a security audit; team contribution is declared by the student."
)


def _serialize_submission(sub: ProjectSubmission) -> dict:
    eval_obj = sub.evaluations.order_by("-created_at").first()
    questions_out = []
    if eval_obj:
        for q in eval_obj.questions.select_related("answer").order_by("id"):
            ans = getattr(q, "answer", None)
            questions_out.append(
                {
                    "id": q.id,
                    "text": q.text,
                    "category": q.category,
                    "difficulty": q.difficulty,
                    "expected_concepts": q.expected_concepts or [],
                    "source_file": q.source_file,
                    "answer": (
                        {
                            "student_answer": ans.student_answer,
                            "score": float(ans.score) if ans.score is not None else None,
                            "feedback": ans.feedback,
                        }
                        if ans
                        else None
                    ),
                }
            )
    return {
        "id": str(sub.id),
        "project_name": sub.project_name,
        "repository_url": sub.repository_url,
        "normalized_repo": sub.repo_full_name,
        "description": sub.description,
        "technology_stack": sub.technology_stack,
        "student_contribution": sub.student_contribution,
        "category": sub.category,
        "status": sub.status,
        "created_at": sub.created_at.isoformat(),
        "evaluation": (
            {
                "id": eval_obj.id,
                "documentation_score": float(eval_obj.documentation_score) if eval_obj.documentation_score is not None else None,
                "architecture_score": float(eval_obj.architecture_score) if eval_obj.architecture_score is not None else None,
                "code_quality_score": float(eval_obj.code_quality_score) if eval_obj.code_quality_score is not None else None,
                "technology_score": float(eval_obj.technology_score) if eval_obj.technology_score is not None else None,
                "understanding_score": float(eval_obj.understanding_score) if eval_obj.understanding_score is not None else None,
                "overall_score": float(eval_obj.overall_score) if eval_obj.overall_score is not None else None,
                "feedback": eval_obj.feedback,
                "strengths": eval_obj.strengths or [],
                "weaknesses": eval_obj.weaknesses or [],
                "summary": eval_obj.summary,
                "architecture_notes": eval_obj.architecture_notes,
                "detected_technologies": eval_obj.technologies or [],
                "limitations": eval_obj.limitations or LIMITATIONS_TEXT,
                "ai_source": eval_obj.ai_source,
                "disclaimer": "Sample feedback (AI offline) — verify important points." if eval_obj.ai_source in ("fallback", "mock") else "AI-generated feedback — verify important points.",
            }
            if eval_obj
            else None
        ),
        "questions": questions_out,
    }


class ProjectListView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        sp = request.user.student_profile
        subs = ProjectSubmission.objects.filter(student=sp).prefetch_related("evaluations__questions__answer").order_by("-created_at")
        return api_ok({"results": [_serialize_submission(s) for s in subs]})


class ProjectSubmitView(APIView):
    permission_classes = [IsStudent]

    def post(self, request):
        sp = request.user.student_profile
        data = request.data or {}
        repo_url = str(data.get("repository_url", "")).strip()
        project_name = str(data.get("project_name", "")).strip()
        if not project_name:
            return api_error("Project name is required.", {"project_name": ["Required."]})
        try:
            owner, repo = parse_repo_url(repo_url)
        except ValidationError as exc:
            return api_error(str(exc.message if hasattr(exc, "message") else exc), {"repository_url": ["Invalid GitHub repository URL."]})

        sub = ProjectSubmission.objects.create(
            student=sp,
            project_name=project_name[:180],
            repository_url=f"https://github.com/{owner}/{repo}",
            repo_full_name=f"{owner}/{repo}",
            description=str(data.get("description", "")).strip(),
            technology_stack=str(data.get("technology_stack", "")).strip()[:255],
            student_contribution=str(data.get("student_contribution", "")).strip(),
            category=str(data.get("category", "Web App")).strip()[:80],
            status="SUBMITTED",
        )
        return api_ok({"project": _serialize_submission(sub)}, "Project submitted. Click Analyze to fetch the repository.", status_code=status.HTTP_201_CREATED)


class ProjectDetailView(APIView):
    permission_classes = [IsStudent]

    def get(self, request, pk):
        sp = request.user.student_profile
        sub = get_object_or_404(ProjectSubmission, pk=pk, student=sp)
        return api_ok({"project": _serialize_submission(sub)})


class ProjectAnalyzeView(APIView):
    permission_classes = [IsStudent]

    def post(self, request, pk):
        sp = request.user.student_profile
        sub = get_object_or_404(ProjectSubmission, pk=pk, student=sp)
        try:
            repo_data = fetch_repository(sub.repository_url, sub.student_contribution)
        except RepoNotAccessibleError as exc:
            return api_error(str(exc), status_code=status.HTTP_404_NOT_FOUND)
        except GitHubRateLimitError as exc:
            return api_error(str(exc), status_code=status.HTTP_503_SERVICE_UNAVAILABLE)
        except GitHubUpstreamError as exc:
            return api_error(str(exc), status_code=status.HTTP_502_BAD_GATEWAY)
        except ValidationError as exc:
            return api_error(str(exc.message if hasattr(exc, "message") else exc))

        sub.status = "FETCHED"
        sub.save(update_fields=["status"])

        ai_payload = {
            "project_name": sub.project_name,
            "category": sub.category,
            "technology_stack": sub.technology_stack,
            "student_contribution": sub.student_contribution or "Full project",
            "languages": repo_data.get("languages", {}),
            "tree_paths": repo_data.get("tree_paths", [])[:80],
            "files": repo_data.get("files", []),
            "repo_data": {
                "description": repo_data.get("description", ""),
                "languages": repo_data.get("languages", {}),
                "readme": (repo_data.get("readme") or "")[:3000],
                "tree_paths": repo_data.get("tree_paths", [])[:80],
                "selected_files": [
                    {"path": f["path"], "excerpt": f["content"][:2000]}
                    for f in repo_data.get("files", [])[:12]
                ],
            },
        }
        try:
            ai_res = run_ai_task("project_questions", ai_payload, user=request.user)
        except AIUnavailableError as exc:
            return api_error(str(exc), status_code=status.HTTP_503_SERVICE_UNAVAILABLE)

        parsed = ai_res["data"]
        meta = ai_res["meta"]
        with transaction.atomic():
            sub.evaluations.all().delete()
            ev = ProjectEvaluation.objects.create(
                submission=sub,
                summary=parsed.get("summary", ""),
                architecture_notes=parsed.get("architecture", ""),
                technologies=parsed.get("technologies", []),
                limitations=LIMITATIONS_TEXT,
                ai_source=meta["source"],
            )
            for seq, q in enumerate(parsed.get("questions", []), start=1):
                ProjectQuestion.objects.create(
                    evaluation=ev,
                    text=q["text"],
                    category=q["category"],
                    difficulty=q["difficulty"],
                    expected_concepts=q.get("expected_concepts", []),
                    source_file=q["source_file"],
                    sequence_number=seq,
                )
            sub.status = "QUESTIONS_READY"
            sub.save(update_fields=["status"])

        return api_ok({"project": _serialize_submission(sub), "meta": meta}, "Repository analyzed and cross-questions generated.")


class ProjectQuestionAnswerView(APIView):
    permission_classes = [IsStudent]

    def post(self, request, pk):
        sp = request.user.student_profile
        q = get_object_or_404(
            ProjectQuestion.objects.select_related("evaluation__submission"),
            pk=pk,
            evaluation__submission__student=sp,
        )
        ans_text = str((request.data or {}).get("student_answer", "")).strip()
        if not ans_text:
            return api_error("Please enter an answer.")
        ans, _ = ProjectAnswer.objects.update_or_create(
            question=q,
            defaults={"student_answer": ans_text},
        )
        return api_ok({"question_id": q.id, "saved": True, "student_answer": ans.student_answer}, "Answer saved.")


class ProjectEvaluateView(APIView):
    permission_classes = [IsStudent]

    def post(self, request, pk):
        sp = request.user.student_profile
        sub = get_object_or_404(ProjectSubmission, pk=pk, student=sp)
        ev = sub.evaluations.order_by("-created_at").first()
        if not ev:
            return api_error("Analyze the repository first to generate cross-questions.")

        questions = list(ev.questions.select_related("answer").order_by("id"))
        qa_payload = []
        for q in questions:
            ans = getattr(q, "answer", None)
            qa_payload.append(
                {
                    "question_id": q.id,
                    "source_file": q.source_file,
                    "question": q.text,
                    "expected_concepts": q.expected_concepts or [],
                    "student_answer": ans.student_answer if ans else "",
                }
            )

        try:
            repo_data = fetch_repository(sub.repository_url, sub.student_contribution)
        except Exception:
            repo_data = {"readme": "", "tree_paths": []}

        ai_payload = {
            "readme_length": len(repo_data.get("readme") or ""),
            "tree_paths": repo_data.get("tree_paths") or [],
            "qa": qa_payload,
            "project_context": {
                "project_name": sub.project_name,
                "technology_stack": sub.technology_stack,
                "readme_length": len(repo_data.get("readme") or ""),
                "file_count": len(repo_data.get("tree_paths") or []),
            },
            "student_answers": qa_payload,
        }
        try:
            ai_res = run_ai_task("project_evaluate", ai_payload, user=request.user)
        except AIUnavailableError as exc:
            return api_error(str(exc), status_code=status.HTTP_503_SERVICE_UNAVAILABLE)

        parsed = ai_res["data"]
        score_by_qid = {int(a["question_id"]): a for a in parsed.get("answer_scores", []) if str(a.get("question_id")).isdigit()}

        ans_scores_list = []
        for q in questions:
            entry = score_by_qid.get(q.id, {"score": 0, "feedback": ""})
            ans, _ = ProjectAnswer.objects.get_or_create(question=q, defaults={"student_answer": ""})
            ans.score = Decimal(str(round(float(entry.get("score", 0)), 1)))
            ans.feedback = str(entry.get("feedback", ""))[:600]
            ans.save(update_fields=["score", "feedback"])
            ans_scores_list.append(float(ans.score))

        doc_s = float(parsed["documentation_score"])
        arch_s = float(parsed["architecture_score"])
        qual_s = float(parsed["code_quality_score"])
        tech_s = float(parsed["technology_score"])
        und_s = round(sum(ans_scores_list) / len(ans_scores_list), 1) if ans_scores_list else 0.0

        # Backend computes weighted overall score: 15 / 20 / 20 / 15 / 30
        overall = round(doc_s * 0.15 + arch_s * 0.20 + qual_s * 0.20 + tech_s * 0.15 + und_s * 0.30, 1)

        ev.documentation_score = Decimal(str(doc_s))
        ev.architecture_score = Decimal(str(arch_s))
        ev.code_quality_score = Decimal(str(qual_s))
        ev.technology_score = Decimal(str(tech_s))
        ev.understanding_score = Decimal(str(und_s))
        ev.overall_score = Decimal(str(overall))
        ev.strengths = parsed.get("strengths", [])
        ev.weaknesses = parsed.get("weaknesses", [])
        ev.feedback = parsed.get("feedback", "")
        ev.limitations = LIMITATIONS_TEXT
        ev.ai_source = ai_res["meta"]["source"]
        ev.save()

        sub.status = "EVALUATED"
        sub.save(update_fields=["status"])
        recalculate_and_save_readiness(sp)

        return api_ok({"project": _serialize_submission(sub), "meta": ai_res["meta"]}, "Project evaluated.")


class ProjectEvaluationReportView(APIView):
    permission_classes = [IsStudent]

    def get(self, request, pk):
        sp = request.user.student_profile
        sub = get_object_or_404(ProjectSubmission, pk=pk, student=sp)
        return api_ok({"project": _serialize_submission(sub)})
