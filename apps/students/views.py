"""Student profile, dashboard, resume pipeline, target role, and notifications views."""

from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.views import APIView

from ai_services.client import AIUnavailableError, run_ai_task
from apps.accounts.permissions import AIRateThrottle, IsStudent
from apps.accounts.security import is_safe_http_url
from apps.assessments.models import AssessmentAttempt
from apps.core.config_service import get_config
from apps.core.models import AIFeedbackReport
from apps.core.responses import api_error, api_ok
from apps.interviews.models import InterviewSession
from apps.placements.eligibility import evaluate_eligibility, normalize_branch
from apps.placements.models import DriveApplication, PlacementDrive
from apps.privacy.scope import has_privacy_grant, log_access
from apps.readiness.models import ReadinessRecord
from apps.readiness.services import serialize_readiness_record
from apps.roadmap.models import Roadmap
from apps.skills.models import JobRole, Skill, SkillGapRun, StudentSkill
from apps.skills.services import run_skill_gap_analysis

from .completion import compute_profile_completion
from .models import Notification, ResumeDocument, StudentProfile
from .resume_service import handle_resume_upload, scrub_pii


def _profile_dict(sp: StudentProfile) -> dict:
    return {
        "id": str(sp.id),
        "first_name": sp.user.first_name,
        "last_name": sp.user.last_name,
        "full_name": sp.user.full_name,
        "email": sp.user.email,
        "department_id": sp.department_id,
        "department_code": sp.department.code,
        "department_name": sp.department.name,
        "batch_id": sp.batch_id,
        "batch_name": sp.batch.batch_name if sp.batch else None,
        "enrollment_number": sp.enrollment_number,
        "college_name": sp.college_name,
        "program": sp.program,
        "current_year": sp.current_year,
        "graduation_year": sp.graduation_year,
        "tenth_percentage": float(sp.tenth_percentage) if sp.tenth_percentage is not None else None,
        "twelfth_percentage": float(sp.twelfth_percentage) if sp.twelfth_percentage is not None else None,
        "diploma_percentage": float(sp.diploma_percentage) if sp.diploma_percentage is not None else None,
        "cgpa": float(sp.cgpa) if sp.cgpa is not None else None,
        "active_backlogs": sp.active_backlogs,
        "total_backlogs": sp.total_backlogs,
        "target_role_id": sp.target_role_id,
        "target_role_title": sp.target_role.title if sp.target_role else None,
        "hours_per_week": sp.hours_per_week,
        "education_path": sp.education_path or ("DIPLOMA" if sp.diploma_percentage is not None and sp.twelfth_percentage is None else "TWELFTH"),
        "semester_sgpa": sp.semester_sgpa or {},
        "preferred_companies": sp.preferred_companies,
        "career_interests": sp.career_interests,
        "certifications": sp.certifications or [],
        "projects": sp.project_list or [],
        "phone": sp.phone,
        "location": sp.location,
        "github_url": sp.github_url,
        "linkedin_url": sp.linkedin_url,
        "portfolio_url": sp.portfolio_url,
        "profile_completion": sp.profile_completion,
        "is_demo": sp.is_demo,
        "updated_at": sp.updated_at.isoformat(),
    }


def _recompute_and_save_completion(sp: StudentProfile) -> dict:
    has_skills = StudentSkill.objects.filter(student=sp).exists()
    has_resume = ResumeDocument.objects.filter(student=sp, is_current=True).exists()
    weights = get_config("profile_completion_weights", None)
    res = compute_profile_completion(
        {
            "first_name": sp.user.first_name,
            "last_name": sp.user.last_name,
            "email": sp.user.email,
            "phone": sp.phone,
            "location": sp.location,
            "tenth_percentage": sp.tenth_percentage,
            "twelfth_percentage": sp.twelfth_percentage,
            "diploma_percentage": sp.diploma_percentage,
            "cgpa": sp.cgpa,
            "active_backlogs": sp.active_backlogs,
            "total_backlogs": sp.total_backlogs,
            "has_skills": has_skills,
            "target_role_id": sp.target_role_id,
            "github_url": sp.github_url,
            "linkedin_url": sp.linkedin_url,
            "portfolio_url": sp.portfolio_url,
            "has_resume": has_resume,
            "has_projects": bool(sp.project_list),
        },
        weights=weights if isinstance(weights, dict) else None,
    )
    sp.profile_completion = int(res["percentage"])
    sp.save(update_fields=["profile_completion", "updated_at"])
    from .completion import DEFAULT_PROFILE_WEIGHTS
    w = weights if isinstance(weights, dict) else DEFAULT_PROFILE_WEIGHTS
    res["sections"] = {
        k: {"complete": bool(ok), "weight": int(w.get(k, 0)), "earned": int(w.get(k, 0)) if ok else 0}
        for k, ok in res["sections"].items()
    }
    return res


def _parse_dec(val, lo: float, hi: float, label: str):
    if val is None or val == "":
        return None
    try:
        dec = Decimal(str(val))
    except (InvalidOperation, ValueError):
        raise ValueError(f"{label} must be a valid number.")
    if float(dec) < lo or float(dec) > hi:
        raise ValueError(f"{label} must be between {lo} and {hi}.")
    return dec


class StudentProfileView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        sp = request.user.student_profile
        completion = _recompute_and_save_completion(sp)
        ratings = {str(r.skill_id): r.self_reported_level for r in StudentSkill.objects.filter(student=sp)}
        return api_ok({"profile": _profile_dict(sp), "completion": completion, "skill_ratings": ratings})

    def patch(self, request):
        sp = request.user.student_profile
        data = request.data or {}
        errors = {}

        if "first_name" in data:
            sp.user.first_name = str(data["first_name"]).strip()[:100]
        if "last_name" in data:
            sp.user.last_name = str(data["last_name"]).strip()[:100]
        sp.user.save(update_fields=["first_name", "last_name", "updated_at"])

        for field, lo, hi, label in (
            ("tenth_percentage", 0, 100, "10th percentage"),
            ("twelfth_percentage", 0, 100, "12th percentage"),
            ("diploma_percentage", 0, 100, "Diploma percentage"),
            ("cgpa", 0, 10, "CGPA"),
        ):
            if field in data:
                try:
                    setattr(sp, field, _parse_dec(data[field], lo, hi, label))
                except ValueError as exc:
                    errors[field] = [str(exc)]

        for int_field in ("active_backlogs", "total_backlogs"):
            if int_field in data:
                raw = data[int_field]
                if raw is None or raw == "":
                    setattr(sp, int_field, None)
                else:
                    try:
                        v = int(raw)
                        if v < 0:
                            errors[int_field] = ["Must be 0 or more."]
                        else:
                            setattr(sp, int_field, v)
                    except (TypeError, ValueError):
                        errors[int_field] = ["Must be a whole number."]

        if (
            sp.active_backlogs is not None
            and sp.total_backlogs is not None
            and sp.active_backlogs > sp.total_backlogs
        ):
            errors["active_backlogs"] = ["Active backlogs cannot exceed total backlogs."]

        if "graduation_year" in data and data["graduation_year"] not in (None, ""):
            try:
                gy = int(data["graduation_year"])
                now_y = timezone.now().year
                if gy < now_y - 4 or gy > now_y + 6:
                    errors["graduation_year"] = [f"Must be between {now_y - 4} and {now_y + 6}."]
                else:
                    sp.graduation_year = gy
            except (TypeError, ValueError):
                errors["graduation_year"] = ["Must be a valid year."]

        if "current_year" in data and data["current_year"] not in (None, ""):
            try:
                sp.current_year = max(1, min(6, int(data["current_year"])))
            except (TypeError, ValueError):
                errors["current_year"] = ["Must be 1 to 6."]

        if "hours_per_week" in data and data["hours_per_week"] not in (None, ""):
            try:
                sp.hours_per_week = max(1, min(80, int(data["hours_per_week"])))
            except (TypeError, ValueError):
                errors["hours_per_week"] = ["Must be 1 to 80."]

        for text_field in ("college_name", "program", "phone", "location"):
            if text_field in data:
                setattr(sp, text_field, str(data[text_field] or "").strip()[:180])

        for url_field in ("github_url", "linkedin_url", "portfolio_url"):
            if url_field in data:
                val = str(data[url_field] or "").strip()
                if val and not is_safe_http_url(val):
                    errors[url_field] = ["Enter a valid http(s) URL."]
                elif url_field == "github_url" and val and "github.com" not in val.lower():
                    errors[url_field] = ["Enter a valid GitHub profile URL."]
                else:
                    setattr(sp, url_field, val)

        if "education_path" in data and data["education_path"] in ("TWELFTH", "DIPLOMA", ""):
            sp.education_path = data["education_path"]
            if sp.education_path == "DIPLOMA":
                sp.twelfth_percentage = None
            elif sp.education_path == "TWELFTH":
                sp.diploma_percentage = None

        if "semester_sgpa" in data:
            raw = data["semester_sgpa"] if isinstance(data["semester_sgpa"], dict) else {}
            clean = {}
            for k, v in raw.items():
                if v in (None, ""):
                    continue
                try:
                    sem, val = int(k), float(v)
                except (TypeError, ValueError):
                    errors["semester_sgpa"] = ["Semester marks must be numbers."]
                    break
                if not 1 <= sem <= 12 or not 0 <= val <= 10:
                    errors["semester_sgpa"] = ["Semester must be 1-12 and SGPA between 0 and 10."]
                    break
                clean[str(sem)] = round(val, 2)
            else:
                sp.semester_sgpa = clean

        for tf in ("preferred_companies", "career_interests"):
            if tf in data:
                setattr(sp, tf, str(data[tf] or "").strip()[:300])

        if "certifications" in data and isinstance(data["certifications"], list):
            sp.certifications = [str(c).strip()[:140] for c in data["certifications"] if str(c).strip()][:15]

        if "projects" in data and isinstance(data["projects"], list):
            projs = []
            for pr in data["projects"][:8]:
                if isinstance(pr, dict) and str(pr.get("name", "")).strip():
                    link = str(pr.get("link", "")).strip()
                    if link and not is_safe_http_url(link):
                        errors["projects"] = ["Project links must start with http:// or https://"]
                        break
                    projs.append({"name": str(pr["name"]).strip()[:100], "description": str(pr.get("description", "")).strip()[:400],
                                  "tech": str(pr.get("tech", "")).strip()[:150], "link": link})
            else:
                sp.project_list = projs

        if errors:
            return api_error("Validation failed.", errors)

        sp.save()
        completion = _recompute_and_save_completion(sp)
        return api_ok({"profile": _profile_dict(sp), "completion": completion}, "Profile updated.")


def _getting_started(sp, completion):
    """Ordered checklist telling the student exactly what to do first and what each step unlocks."""
    from apps.projects.models import ProjectSubmission
    sec = completion.get("sections", {})
    acad = bool(sec.get("academic", {}).get("complete") if isinstance(sec.get("academic"), dict) else sec.get("academic"))
    has_role = bool(sp.target_role_id)
    assessed = StudentSkill.objects.filter(student=sp, assessed_level__isnull=False).exists()
    has_roadmap = Roadmap.objects.filter(student=sp, status="ACTIVE").exists()
    resume = ResumeDocument.objects.filter(student=sp, is_current=True).exists()
    tests = AssessmentAttempt.objects.filter(student=sp, status__in=["SUBMITTED", "AUTO_SUBMITTED"]).exists()
    interview = InterviewSession.objects.filter(student=sp, status="COMPLETED").exists()
    project = ProjectSubmission.objects.filter(student=sp).exists()
    applied = DriveApplication.objects.filter(student=sp).exists()
    steps = [
        ("profile", "Fill your academic marks", "10th, 12th or diploma, CGPA, backlogs. Needed for company eligibility.", "/student/profile", acad),
        ("role", "Choose your target role", "Pick the job you want. Skill gap, roadmap and interviews are built for this role.", "/student/career-goals", has_role),
        ("skills", "Take the skill quiz", "Rate your skills and take the quiz to see your real skill gaps.", "/student/skill-assessment", assessed),
        ("roadmap", "Generate your roadmap", "A step-by-step learning plan made from your gaps (needs role + skill quiz).", "/student/roadmap", has_roadmap),
        ("resume", "Upload and analyze your resume", "Optional but useful: finds your skills and gives improvement tips.", "/student/resume", resume),
        ("tests", "Attempt a practice test", "Technical and aptitude tests feed your readiness score.", "/student/assessments", tests),
        ("interview", "Do a mock interview", "Needs a target role. Answer 5 questions and get a scored report.", "/student/interviews", interview),
        ("project", "Submit a GitHub project", "Answer AI cross-questions about your own project.", "/student/projects", project),
        ("drives", "Check company eligibility", "See which company drives you qualify for and apply.", "/student/eligibility", applied),
    ]
    out, first_open = [], True
    for key, title, why, link, done in steps:
        out.append({"key": key, "title": title, "why": why, "link": link, "done": bool(done), "is_next": (not done) and first_open})
        if not done:
            first_open = False
    return out


def _my_faculty(sp):
    """Faculty members assigned (by Admin) to this student's batch. Read-only, name/designation/email only."""
    if not sp.batch_id:
        return []
    from apps.accounts.models import FacultyBatchAssignment
    rows = FacultyBatchAssignment.objects.filter(batch_id=sp.batch_id, faculty__user__account_status="ACTIVE").select_related("faculty__user")
    return [{"name": a.faculty.user.full_name, "designation": a.faculty.designation, "email": a.faculty.user.email} for a in rows]


class StudentDashboardView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        sp = request.user.student_profile
        completion = _recompute_and_save_completion(sp)

        # Latest readiness
        readiness_rec = ReadinessRecord.objects.filter(student=sp).order_by("-calculated_at").first()
        readiness = serialize_readiness_record(readiness_rec) if readiness_rec else None

        # Latest gap summary
        gap_run = None
        if sp.target_role_id:
            gap_run = SkillGapRun.objects.filter(student=sp, job_role_id=sp.target_role_id).order_by("-created_at").first()
        gap_summary = {"strong": 0, "moderate": 0, "high": 0, "not_assessed": 0}
        top_gaps = []
        if gap_run:
            recs = list(gap_run.records.select_related("skill").order_by("-priority_score"))
            for r in recs:
                gap_summary[r.gap_class.lower()] = gap_summary.get(r.gap_class.lower(), 0) + 1
            top_gaps = [
                {
                    "skill": r.skill.name,
                    "required_level": r.required_level,
                    "effective_level": r.effective_level,
                    "gap": r.gap,
                    "gap_class": r.gap_class,
                    "priority": r.priority,
                    "priority_score": float(r.priority_score) if r.priority_score is not None else None,
                }
                for r in recs[:6]
            ]

        # Active roadmap
        roadmap = Roadmap.objects.filter(student=sp, status="ACTIVE").order_by("-generated_at").first()
        roadmap_summary = None
        if roadmap:
            roadmap_summary = {
                "id": str(roadmap.id),
                "job_role_title": roadmap.job_role.title,
                "version": roadmap.version,
                "total_tasks": roadmap.total_tasks,
                "completed_tasks": roadmap.completed_tasks,
                "progress_percentage": float(roadmap.progress_percentage),
            }

        # Recent assessments
        recent_attempts = [
            {
                "id": str(a.id),
                "title": a.assessment.title,
                "topic": a.assessment.topic,
                "score_percentage": float(a.score_percentage),
                "accuracy_percentage": float(a.accuracy_percentage),
                "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
            }
            for a in AssessmentAttempt.objects.select_related("assessment")
            .filter(student=sp, status__in=("SUBMITTED", "AUTO_SUBMITTED"))
            .order_by("-submitted_at")[:5]
        ]

        # Latest interview
        latest_int = (
            InterviewSession.objects.filter(student=sp, status="COMPLETED")
            .order_by("-completed_at")
            .first()
        )
        latest_interview = (
            {
                "id": str(latest_int.id),
                "interview_type": latest_int.interview_type,
                "overall_score": float(latest_int.overall_score) if latest_int.overall_score is not None else None,
                "completed_at": latest_int.completed_at.isoformat() if latest_int.completed_at else None,
            }
            if latest_int
            else None
        )

        # Drives eligibility counts
        drives = PlacementDrive.objects.filter(status__in=("PUBLISHED", "REGISTRATION_OPEN")).prefetch_related("criteria")
        student_facts = {
            "CGPA": float(sp.cgpa) if sp.cgpa is not None else None,
            "TENTH": float(sp.tenth_percentage) if sp.tenth_percentage is not None else None,
            "TWELFTH": float(sp.twelfth_percentage) if sp.twelfth_percentage is not None else None,
            "DIPLOMA": float(sp.diploma_percentage) if sp.diploma_percentage is not None else None,
            "ACTIVE_BACKLOGS": sp.active_backlogs,
            "TOTAL_BACKLOGS": sp.total_backlogs,
            "BRANCH": normalize_branch(sp.department.code),
            "GRAD_YEAR": sp.graduation_year,
        }
        eligible_count = 0
        not_eligible_count = 0
        for d in drives:
            crit_list = [
                {
                    "type": c.criterion_type,
                    "op": c.operator,
                    "value": c.value,
                    "mandatory": c.is_mandatory,
                    "group": c.group_name or None,
                }
                for c in d.criteria.all()
            ]
            ev = evaluate_eligibility(crit_list, student_facts)
            if ev["overall"] in ("ELIGIBLE", "CONDITIONALLY_ELIGIBLE"):
                eligible_count += 1
            elif ev["overall"] == "NOT_ELIGIBLE":
                not_eligible_count += 1

        # Next best action
        if sp.profile_completion < 50:
            next_action = {"label": "Complete your profile", "reason": "Add academic details so eligibility and readiness stay accurate.", "href": "/student/profile"}
        elif not sp.target_role_id:
            next_action = {"label": "Choose a target role", "reason": "Select a job role to unlock skill-gap analysis and your roadmap.", "href": "/student/career-goals"}
        elif not recent_attempts:
            next_action = {"label": "Take a skill quiz", "reason": "Build verified evidence instead of relying on self-ratings.", "href": "/student/assessments"}
        elif gap_summary["high"] > 0 and (not roadmap or roadmap.completed_tasks == 0):
            next_action = {"label": "Start your learning roadmap", "reason": f"You have {gap_summary['high']} high-priority skill gap(s) to close.", "href": "/student/roadmap"}
        elif not latest_interview:
            next_action = {"label": "Take a mock interview", "reason": "Complete a structured rubric-scored practice interview.", "href": "/student/mock-interviews"}
        else:
            next_action = {"label": "Review readiness & practice", "reason": "Check your weakest readiness category and drive eligibility.", "href": "/student/readiness"}

        return api_ok(
            {
                "profile": _profile_dict(sp),
                "completion": completion,
                "readiness": readiness,
                "skill_gap_summary": gap_summary,
                "top_gaps": top_gaps,
                "roadmap": roadmap_summary,
                "recent_assessments": recent_attempts,
                "latest_interview": latest_interview,
                "drives_summary": {
                    "eligible": eligible_count,
                    "not_eligible": not_eligible_count,
                    "applied": DriveApplication.objects.filter(student=sp, application_status="APPLIED").count(),
                },
                "next_best_action": next_action,
                "my_faculty": _my_faculty(sp),
                "getting_started": _getting_started(sp, completion),
                "unread_notifications": Notification.objects.filter(user=request.user, is_read=False).count(),
            }
        )


@api_view(["POST"])
@permission_classes([IsStudent])
def select_target_role_view(request):
    sp = request.user.student_profile
    role_id = (request.data or {}).get("job_role_id")
    role = get_object_or_404(JobRole, pk=role_id, is_active=True)
    sp.target_role = role
    sp.save(update_fields=["target_role", "updated_at"])
    _recompute_and_save_completion(sp)
    run = run_skill_gap_analysis(sp, role, trigger="ROLE_CHANGE")
    return api_ok(
        {
            "target_role": {"id": role.id, "title": role.title, "domain": role.domain},
            "gap_run_id": str(run.id) if run else None,
        },
        f"Target role updated to {role.title}.",
    )


class ResumeUploadView(APIView):
    permission_classes = [IsStudent]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        uploaded = request.FILES.get("resume") or request.FILES.get("file")
        if not uploaded:
            return api_error("Please attach a PDF file under field 'resume'.")
        try:
            doc, err_code = handle_resume_upload(request.user.student_profile, uploaded)
        except ValidationError as exc:
            return api_error(str(exc.message if hasattr(exc, "message") else exc))

        _recompute_and_save_completion(request.user.student_profile)
        if err_code == "SCANNED_OR_EMPTY":
            return api_ok(
                {
                    "id": str(doc.id),
                    "original_name": doc.original_name,
                    "status": doc.status,
                    "error_code": "SCANNED_OR_EMPTY",
                    "message": "This PDF appears to be scanned or contains fewer than 200 readable characters. OCR is planned for a future release.",
                },
                "Scanned or empty PDF detected — AI analysis was skipped.",
            )
        return api_ok(
            {
                "id": str(doc.id),
                "original_name": doc.original_name,
                "size_bytes": doc.size_bytes,
                "extracted_text_length": doc.extracted_text_length,
                "status": doc.status,
            },
            "Resume uploaded and text extracted.",
            status_code=status.HTTP_201_CREATED,
        )


@api_view(["POST"])
@permission_classes([IsStudent])
@throttle_classes([AIRateThrottle])
def resume_analyze_view(request):
    sp = request.user.student_profile
    doc = ResumeDocument.objects.filter(student=sp, is_current=True).order_by("-created_at").first()
    if not doc:
        return api_error("Please upload a resume PDF first.", status_code=status.HTTP_404_NOT_FOUND)
    if doc.extracted_text_length < 200:
        return api_error("Cannot run AI analysis on a scanned or empty PDF.")

    scrubbed = scrub_pii(doc.extracted_text)
    target_role = sp.target_role.title if sp.target_role else "Software Engineer"
    try:
        ai_res = run_ai_task(
            "resume_analysis",
            {"resume_text": scrubbed[:12000], "target_role": target_role},
            user=request.user,
        )
    except AIUnavailableError as exc:
        return api_error(str(exc), status_code=status.HTTP_503_SERVICE_UNAVAILABLE)

    doc.ai_report = {**ai_res["data"], "_meta": ai_res["meta"]}
    doc.status = "ANALYSED"
    doc.save(update_fields=["ai_report", "status"])
    return api_ok(
        {"id": str(doc.id), "status": doc.status, "report": ai_res["data"], "meta": ai_res["meta"]},
        "Resume analysis completed. Please review before confirming.",
    )


@api_view(["GET"])
@permission_classes([IsStudent])
def resume_report_view(request):
    sp = request.user.student_profile
    doc = ResumeDocument.objects.filter(student=sp, is_current=True).order_by("-created_at").first()
    if not doc:
        return api_ok({"resume": None})
    return api_ok(
        {
            "resume": {
                "id": str(doc.id),
                "original_name": doc.original_name,
                "size_bytes": doc.size_bytes,
                "extracted_text_length": doc.extracted_text_length,
                "status": doc.status,
                "ai_report": doc.ai_report,
                "created_at": doc.created_at.isoformat(),
            }
        }
    )


@api_view(["POST"])
@permission_classes([IsStudent])
@transaction.atomic
def resume_confirm_view(request):
    """Copy ONLY student-selected skills into StudentSkill as unverified self-ratings (BR-11)."""
    sp = request.user.student_profile
    doc = ResumeDocument.objects.filter(student=sp, is_current=True).order_by("-created_at").first()
    if not doc:
        return api_error("No resume uploaded.", status_code=status.HTTP_404_NOT_FOUND)

    selected_skills = (request.data or {}).get("selected_skills", [])
    if not isinstance(selected_skills, list):
        return api_error("selected_skills must be a list of skill names.")

    saved_skills = []
    for name in selected_skills:
        skill = Skill.objects.filter(name__iexact=str(name).strip(), is_active=True).first()
        if not skill:
            continue
        ss, _ = StudentSkill.objects.get_or_create(student=sp, skill=skill)
        if ss.self_reported_level is None:
            ss.self_reported_level = 2
        if ss.assessed_level is None:
            ss.effective_level = min(ss.self_reported_level, 2)
            ss.evidence_status = "UNVERIFIED"
        ss.save()
        saved_skills.append(skill.name)

    doc.status = "CONFIRMED"
    doc.save(update_fields=["status"])
    _recompute_and_save_completion(sp)
    if sp.target_role:
        run_skill_gap_analysis(sp, sp.target_role, trigger="MANUAL")
    return api_ok({"confirmed_skills": saved_skills, "status": doc.status}, "Selected skills saved to your profile.")


@api_view(["GET"])
def resume_download_view(request, pk):
    """Authenticated download only: checks ownership or RESUME privacy sharing."""
    doc = get_object_or_404(ResumeDocument.objects.select_related("student"), pk=pk)
    if request.user.role == "STUDENT":
        if doc.student.user_id != request.user.id:
            return api_error("Not found.", status_code=status.HTTP_404_NOT_FOUND)
    elif request.user.role in ("TPO", "FACULTY"):
        if not has_privacy_grant(doc.student, "RESUME"):
            return api_error("Student has not shared their resume.", status_code=status.HTTP_403_FORBIDDEN)
        log_access(request.user, doc.student, "RESUME")
    elif request.user.role != "ADMIN":
        return api_error("Forbidden.", status_code=status.HTTP_403_FORBIDDEN)

    resumes_root = Path(settings.RESUMES_ROOT).resolve()
    path = (resumes_root / Path(doc.stored_filename).name).resolve()
    if not str(path).startswith(str(resumes_root)) or not path.is_file():
        return api_error("File not found.", status_code=status.HTTP_404_NOT_FOUND)
    return FileResponse(path.open("rb"), as_attachment=True, filename=doc.original_name)


class NotificationsView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        rows = [
            {
                "id": n.id,
                "title": n.title,
                "body": n.body,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in Notification.objects.filter(user=request.user).order_by("-created_at")[:40]
        ]
        unread = Notification.objects.filter(user=request.user, is_read=False).count()
        return api_ok({"results": rows, "unread_count": unread})

    def post(self, request):
        nid = (request.data or {}).get("id")
        if nid:
            Notification.objects.filter(user=request.user, id=nid).update(is_read=True)
        else:
            Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        return api_ok({}, "Notifications marked as read.")


@api_view(["POST"])
@permission_classes([IsStudent])
def ai_feedback_report_view(request):
    data = request.data or {}
    task = str(data.get("task", "general")).strip()[:60]
    reason = str(data.get("reason", "")).strip()[:1000]
    if not reason:
        return api_error("Please describe what seemed incorrect in the AI feedback.")
    rep = AIFeedbackReport.objects.create(
        user=request.user,
        entity_type=task,
        entity_id=str(data.get("entity_id", ""))[:64],
        reason=reason,
    )
    return api_ok({"id": rep.id}, "Thank you — your report has been saved for review.", status_code=status.HTTP_201_CREATED)
