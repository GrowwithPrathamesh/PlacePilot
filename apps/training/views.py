"""TPO and Faculty analytics, drives, bottleneck funnel, and training views."""

from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.views import APIView

from apps.accounts.audit import log_audit
from apps.accounts.models import AcademicBatch, Department, FacultyBatchAssignment
from apps.accounts.permissions import IsFaculty, IsTPO
from apps.accounts.security import get_client_ip
from apps.companies.models import Company
from apps.core.responses import api_error, api_ok
from apps.placements.eligibility import evaluate_eligibility
from apps.placements.models import (
    DriveApplication,
    DriveStage,
    DriveStageResult,
    EligibilityCriterion,
    PlacementDrive,
)
from apps.placements.views import branch_alias_map, build_student_facts
from apps.privacy.scope import (
    get_student_privacy_map,
    has_privacy_grant,
    latest_per_student,
    log_access,
    preload_privacy,
    students_in_scope,
)
from apps.readiness.models import ReadinessRecord
from apps.readiness.services import serialize_readiness_record
from apps.roadmap.models import Roadmap
from apps.skills.models import JobRole, Skill, SkillGapRecord, SkillGapRun

from .analytics_engine import funnel, training_priority
from .models import TrainingActivity, TrainingRecommendation


def _compute_batch_skill_gaps(students_qs) -> tuple[list[dict], int]:
    """Compute batch skill gap table respecting ASSESSMENT privacy toggle (BR-12)."""
    students = preload_privacy(list(students_qs))
    sharing_students = [s for s in students if has_privacy_grant(s, "ASSESSMENT")]
    not_sharing_count = len(students) - len(sharing_students)

    runs = latest_per_student(SkillGapRun.objects.all(), sharing_students, "created_at")
    records_by_run: dict = {}
    for rec in SkillGapRecord.objects.filter(run_id__in=[r.id for r in runs.values()]).select_related("skill"):
        records_by_run.setdefault(rec.run_id, []).append(rec)

    stats: dict[int, dict] = {}
    for s in sharing_students:
        run = runs.get(s.id)
        if not run:
            continue
        for rec in records_by_run.get(run.id, []):
            entry = stats.setdefault(
                rec.skill_id,
                {"skill_id": rec.skill_id, "skill": rec.skill.name, "category": rec.skill.category, "assessed": 0, "gap_count": 0, "not_assessed": 0},
            )
            if rec.gap is None:
                entry["not_assessed"] += 1
            else:
                entry["assessed"] += 1
                if rec.gap > 0:
                    entry["gap_count"] += 1

    out = []
    for entry in stats.values():
        assessed = entry["assessed"]
        gap_pct = round((entry["gap_count"] / assessed) * 100, 1) if assessed > 0 else None
        prio = training_priority(entry["gap_count"], assessed)
        out.append(
            {
                **entry,
                "gap_percentage": gap_pct,
                "recommended_priority": prio,
                "small_group_note": "Small group - interpret carefully" if 0 < assessed < 5 else None,
            }
        )
    out.sort(key=lambda x: (-(x["gap_percentage"] or -1), -x["gap_count"], x["skill"]))
    return out, not_sharing_count


def _build_scoped_student_row(viewer, sp, include_log: bool = False, extras: dict | None = None) -> dict:
    pmap = get_student_privacy_map(sp)
    extras = extras or {}
    row = {
        "id": str(sp.id),
        "full_name": sp.user.full_name,
        "email": sp.user.email,
        "department_code": sp.department.code,
        "batch_name": sp.batch.batch_name if sp.batch else None,
        "enrollment_number": sp.enrollment_number,
        "target_role_title": sp.target_role.title if sp.target_role else None,
        "profile_completion": sp.profile_completion,
        "is_demo": sp.is_demo,
        "privacy": pmap,
    }
    if pmap.get("ACADEMIC"):
        row["academic"] = {
            "cgpa": float(sp.cgpa) if sp.cgpa is not None else None,
            "tenth_percentage": float(sp.tenth_percentage) if sp.tenth_percentage is not None else None,
            "twelfth_percentage": float(sp.twelfth_percentage) if sp.twelfth_percentage is not None else None,
            "diploma_percentage": float(sp.diploma_percentage) if sp.diploma_percentage is not None else None,
            "active_backlogs": sp.active_backlogs,
            "total_backlogs": sp.total_backlogs,
        }
        if include_log:
            log_access(viewer, sp, "ACADEMIC")
    else:
        row["academic"] = None

    if pmap.get("READINESS"):
        rec = extras["readiness"].get(sp.id) if "readiness" in extras else ReadinessRecord.objects.filter(student=sp).order_by("-calculated_at").first()
        row["readiness"] = serialize_readiness_record(rec) if rec else None
        if include_log:
            log_access(viewer, sp, "READINESS")
    else:
        row["readiness"] = None

    if pmap.get("ROADMAP"):
        rm = extras["roadmap"].get(sp.id) if "roadmap" in extras else Roadmap.objects.filter(student=sp, status="ACTIVE").order_by("-generated_at").first()
        row["roadmap"] = {"progress_percentage": float(rm.progress_percentage), "completed_tasks": rm.completed_tasks, "total_tasks": rm.total_tasks} if rm else None
        if include_log:
            log_access(viewer, sp, "ROADMAP")
    else:
        row["roadmap"] = None

    if pmap.get("ASSESSMENT"):
        run = extras["gap_run"].get(sp.id) if "gap_run" in extras else SkillGapRun.objects.filter(student=sp).order_by("-created_at").first()
        if run:
            if "gap_counts" in extras:
                counts = extras["gap_counts"].get(run.id, {})
                high_gaps, mod_gaps = counts.get("HIGH", 0), counts.get("MODERATE", 0)
            else:
                high_gaps = run.records.filter(gap_class="HIGH").count()
                mod_gaps = run.records.filter(gap_class="MODERATE").count()
            row["assessment_summary"] = {"high_gaps": high_gaps, "moderate_gaps": mod_gaps}
        else:
            row["assessment_summary"] = None
        if include_log:
            log_access(viewer, sp, "ASSESSMENT")
    else:
        row["assessment_summary"] = None

    return row


def _scoped_rows(viewer, queryset, limit: int = 200) -> list:
    """Build list rows for many students with a constant number of queries."""
    students = preload_privacy(list(queryset[:limit]))
    runs = latest_per_student(SkillGapRun.objects.all(), students, "created_at")
    counts: dict = {}
    for run_id, gap_class, n in (
        SkillGapRecord.objects.filter(run_id__in=[r.id for r in runs.values()], gap_class__in=["HIGH", "MODERATE"])
        .values_list("run_id", "gap_class").annotate(n=Count("id"))
    ):
        counts.setdefault(run_id, {})[gap_class] = n
    extras = {
        "readiness": latest_per_student(ReadinessRecord.objects.all(), students, "calculated_at"),
        "roadmap": latest_per_student(Roadmap.objects.filter(status="ACTIVE"), students, "generated_at"),
        "gap_run": runs,
        "gap_counts": counts,
    }
    return [_build_scoped_student_row(viewer, s, include_log=False, extras=extras) for s in students]


def _apply_filters(request, qs):
    dept_id = request.query_params.get("department_id")
    batch_id = request.query_params.get("batch_id")
    role_id = request.query_params.get("role_id")
    if dept_id and str(dept_id).isdigit():
        qs = qs.filter(department_id=int(dept_id))
    if batch_id and str(batch_id).isdigit():
        qs = qs.filter(batch_id=int(batch_id))
    if role_id and str(role_id).isdigit():
        qs = qs.filter(target_role_id=int(role_id))
    return qs


# ==================== TPO APIs (/api/v1/tpo/) ====================

class TPODashboardView(APIView):
    permission_classes = [IsTPO]

    def get(self, request):
        base_qs = _apply_filters(request, students_in_scope(request.user))
        students = preload_privacy(list(base_qs))
        latest_readiness = latest_per_student(ReadinessRecord.objects.all(), students, "calculated_at")
        total_students = len(students)
        since_30 = timezone.now() - timedelta(days=30)
        active_30d = sum(1 for s in students if s.user.last_login and s.user.last_login >= since_30)
        include_provisional = str(request.query_params.get("include_provisional", "")).lower() in ("1", "true", "yes")

        readiness_vals = []
        not_sharing_readiness = 0
        for s in students:
            if not has_privacy_grant(s, "READINESS"):
                not_sharing_readiness += 1
                continue
            rec = latest_readiness.get(s.id)
            if not rec or rec.overall_score is None:
                continue
            if rec.is_complete or include_provisional:
                readiness_vals.append(float(rec.overall_score))

        avg_readiness = round(sum(readiness_vals) / len(readiness_vals), 1) if readiness_vals else None
        top_gaps, not_sharing_assess = _compute_batch_skill_gaps(base_qs)

        drives = PlacementDrive.objects.exclude(status="DRAFT").select_related("company", "job_role").prefetch_related("criteria")
        alias_map = branch_alias_map()
        drive_summaries = []
        for d in drives:
            crit_dicts = [
                {"type": c.criterion_type, "op": c.operator, "value": c.value, "mandatory": c.is_mandatory, "group": c.group_name or None}
                for c in d.criteria.all()
            ]
            eligible_cnt = 0
            for s in students:
                if has_privacy_grant(s, "ACADEMIC"):
                    ev = evaluate_eligibility(crit_dicts, build_student_facts(s, alias_map))
                    if ev["overall"] in ("ELIGIBLE", "CONDITIONALLY_ELIGIBLE"):
                        eligible_cnt += 1
            drive_summaries.append(
                {
                    "id": str(d.id),
                    "title": d.title,
                    "company_name": d.company.name,
                    "status": d.status,
                    "eligible_count": eligible_cnt,
                    "applied_count": DriveApplication.objects.filter(drive=d, application_status="APPLIED").count(),
                    "is_demo": d.is_demo,
                }
            )

        recs = [
            {
                "id": r.id,
                "skill_name": r.skill.name if r.skill else None,
                "topic": r.topic,
                "reason": r.reason,
                "priority": r.priority,
                "source": r.source,
                "status": r.status,
                "gap_percentage": float(r.gap_percentage) if r.gap_percentage is not None else None,
            }
            for r in TrainingRecommendation.objects.select_related("skill").filter(status="SUGGESTED").order_by("-created_at")[:5]
        ]

        return api_ok(
            {
                "kpis": {
                    "total_students": total_students,
                    "verified_students": total_students,
                    "active_30d": active_30d,
                    "avg_readiness": avg_readiness,
                    "readiness_sample_size": len(readiness_vals),
                    "not_sharing_readiness": not_sharing_readiness,
                    "active_drives": drives.filter(status__in=("PUBLISHED", "REGISTRATION_OPEN", "IN_PROGRESS")).count(),
                    "pending_recommendations": TrainingRecommendation.objects.filter(status="SUGGESTED").count(),
                },
                "filters": {
                    "departments": list(Department.objects.filter(is_active=True).values("id", "code", "name")),
                    "batches": list(AcademicBatch.objects.filter(is_active=True).values("id", "batch_name")),
                    "roles": list(JobRole.objects.filter(is_active=True).values("id", "title")),
                },
                "top_skill_gaps": top_gaps[:6],
                "not_sharing_assessment_count": not_sharing_assess,
                "drives": drive_summaries,
                "pending_training": recs,
                "is_demo_batch": any(s.is_demo for s in students),
            }
        )


class TPOStudentsView(APIView):
    permission_classes = [IsTPO]

    def get(self, request):
        qs = _apply_filters(request, students_in_scope(request.user))
        q = (request.query_params.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(user__first_name__icontains=q) | Q(user__last_name__icontains=q) | Q(enrollment_number__icontains=q))
        rows = _scoped_rows(request.user, qs)
        return api_ok({"results": rows})


class TPOStudentDetailView(APIView):
    permission_classes = [IsTPO]

    def get(self, request, pk):
        sp = get_object_or_404(students_in_scope(request.user), pk=pk)
        return api_ok({"student": _build_scoped_student_row(request.user, sp, include_log=True)})


class TPOSkillGapsView(APIView):
    permission_classes = [IsTPO]

    def get(self, request):
        qs = _apply_filters(request, students_in_scope(request.user))
        gaps, not_sharing = _compute_batch_skill_gaps(qs)
        return api_ok({"skills": gaps, "not_sharing_count": not_sharing, "total_in_scope": qs.count()})


class TPOAnalyticsView(APIView):
    permission_classes = [IsTPO]

    def get(self, request):
        qs = _apply_filters(request, students_in_scope(request.user))
        students = preload_privacy(list(qs))
        latest_readiness = latest_per_student(ReadinessRecord.objects.all(), students, "calculated_at")
        bands = {
            "Needs significant improvement (0-39)": 0,
            "Developing (40-59)": 0,
            "Progressing (60-74)": 0,
            "Preparation strong (75-89)": 0,
            "Highly prepared (90-100)": 0,
            "Not shared": 0,
            "No evidence yet": 0,
        }
        for s in students:
            if not has_privacy_grant(s, "READINESS"):
                bands["Not shared"] += 1
                continue
            rec = latest_readiness.get(s.id)
            if not rec or rec.overall_score is None:
                bands["No evidence yet"] += 1
                continue
            sc = float(rec.overall_score)
            if sc < 40:
                bands["Needs significant improvement (0-39)"] += 1
            elif sc < 60:
                bands["Developing (40-59)"] += 1
            elif sc < 75:
                bands["Progressing (60-74)"] += 1
            elif sc < 90:
                bands["Preparation strong (75-89)"] += 1
            else:
                bands["Highly prepared (90-100)"] += 1

        gaps, not_sharing = _compute_batch_skill_gaps(qs)
        activities = [
            {
                "id": a.id,
                "title": a.title,
                "status": a.status,
                "baseline_gap_percentage": float(a.baseline_gap_percentage) if a.baseline_gap_percentage is not None else None,
                "followup_gap_percentage": float(a.followup_gap_percentage) if a.followup_gap_percentage is not None else None,
            }
            for a in TrainingActivity.objects.order_by("-created_at")[:15]
        ]
        return api_ok(
            {
                "readiness_distribution": bands,
                "skill_gaps": gaps[:10],
                "not_sharing_assessment": not_sharing,
                "training_effectiveness": activities,
                "total_in_scope": len(students),
            }
        )


class TPOBottlenecksView(APIView):
    permission_classes = [IsTPO]

    def get(self, request):
        drive_id = request.query_params.get("drive")
        drives = list(PlacementDrive.objects.select_related("company").prefetch_related("stages").order_by("-created_at"))
        if not drives:
            return api_ok({"drives": [], "stages": [], "rows": [], "largest_drop_count": None, "largest_drop_pct": None})

        drive = next((d for d in drives if str(d.id) == str(drive_id)), drives[0])
        stages = list(drive.stages.order_by("sequence_number"))

        stage_counts = []
        pending_total = 0
        withdrawn_total = 0
        for st in stages:
            res_qs = DriveStageResult.objects.filter(stage=st)
            passed = res_qs.filter(status="PASSED").count()
            pending = res_qs.filter(status="PENDING").count()
            withdrawn = res_qs.filter(status="WITHDRAWN").count()
            pending_total += pending
            withdrawn_total += withdrawn
            stage_counts.append((st.name, passed))

        calc = funnel(stage_counts) if len(stage_counts) >= 2 else {"rows": [], "largest_drop_count": None, "largest_drop_pct": None}
        return api_ok(
            {
                "drive": {"id": str(drive.id), "title": drive.title, "company_name": drive.company.name, "is_demo": drive.is_demo},
                "drives": [{"id": str(d.id), "title": d.title, "company_name": d.company.name} for d in drives],
                "stages": [{"name": name, "count": cnt} for name, cnt in stage_counts],
                "rows": calc["rows"],
                "largest_drop_count": calc["largest_drop_count"],
                "largest_drop_pct": calc["largest_drop_pct"],
                "pending": pending_total,
                "withdrawn": withdrawn_total,
            }
        )


class TPODrivesView(APIView):
    permission_classes = [IsTPO]

    def get(self, request):
        drives = PlacementDrive.objects.select_related("company", "job_role").prefetch_related("criteria", "stages").order_by("-created_at")
        rows = [
            {
                "id": str(d.id),
                "company_id": d.company_id,
                "company_name": d.company.name,
                "job_role_id": d.job_role_id,
                "job_role_title": d.job_role.title,
                "title": d.title,
                "description": d.description,
                "status": d.status,
                "drive_date": d.drive_date.isoformat(),
                "application_deadline": d.application_deadline.isoformat(),
                "criteria_version": d.criteria_version,
                "is_demo": d.is_demo,
                "applications_count": DriveApplication.objects.filter(drive=d, application_status="APPLIED").count(),
                "criteria": [
                    {
                        "id": c.id,
                        "criterion_type": c.criterion_type,
                        "operator": c.operator,
                        "value": c.value,
                        "is_mandatory": c.is_mandatory,
                        "group_name": c.group_name,
                        "description": c.description,
                    }
                    for c in d.criteria.all().order_by("id")
                ],
                "stages": [
                    {"id": s.id, "name": s.name, "sequence_number": s.sequence_number}
                    for s in d.stages.all().order_by("sequence_number")
                ],
            }
            for d in drives
        ]
        return api_ok(
            {
                "results": rows,
                "companies": list(Company.objects.filter(is_active=True).values("id", "name")),
                "roles": list(JobRole.objects.filter(is_active=True).values("id", "title")),
            }
        )

    @transaction.atomic
    def post(self, request):
        data = request.data or {}
        company_id = data.get("company_id")
        company_name = str(data.get("company_name", "")).strip()
        if company_id:
            company = get_object_or_404(Company, pk=company_id)
        elif company_name:
            company, _ = Company.objects.get_or_create(name=company_name, defaults={"is_active": True})
        else:
            return api_error("Select or enter a company.")

        role = get_object_or_404(JobRole, pk=data.get("job_role_id"))
        title = str(data.get("title", "")).strip() or f"{company.name} — {role.title}"
        try:
            drive_date = timezone.datetime.fromisoformat(str(data.get("drive_date")).replace("Z", "+00:00"))
            deadline = timezone.datetime.fromisoformat(str(data.get("application_deadline")).replace("Z", "+00:00"))
        except Exception:
            drive_date = timezone.now() + timedelta(days=30)
            deadline = timezone.now() + timedelta(days=14)
        if deadline >= drive_date:
            return api_error("Application deadline must be before the drive date.")

        drive = PlacementDrive.objects.create(
            company=company,
            job_role=role,
            title=title,
            description=str(data.get("description", "")).strip(),
            drive_date=drive_date,
            application_deadline=deadline,
            status="DRAFT",
            criteria_version=1,
            created_by=request.user,
        )
        for c in data.get("criteria", []):
            EligibilityCriterion.objects.create(
                drive=drive,
                criterion_type=str(c.get("criterion_type", "CGPA")).upper(),
                operator=str(c.get("operator", "GTE")).upper(),
                value=c.get("value", 0),
                is_mandatory=bool(c.get("is_mandatory", True)),
                group_name=str(c.get("group_name", "") or "").strip(),
                description=str(c.get("description", "") or "").strip(),
            )
        default_stages = data.get("stages") or ["Registered", "Eligible", "Applied", "Aptitude Test", "Technical Interview", "HR Interview", "Selected"]
        for seq, st_name in enumerate(default_stages, start=1):
            DriveStage.objects.create(drive=drive, name=str(st_name).strip(), sequence_number=seq)

        log_audit(request.user, "DRIVE_CREATE", "PlacementDrive", drive.id, f"Created drive '{drive.title}'.", ip_address=get_client_ip(request))
        return api_ok({"id": str(drive.id), "title": drive.title}, "Draft drive created.", status_code=status.HTTP_201_CREATED)


class TPODriveDetailView(APIView):
    permission_classes = [IsTPO]

    @transaction.atomic
    def patch(self, request, pk):
        drive = get_object_or_404(PlacementDrive, pk=pk)
        data = request.data or {}
        if "title" in data:
            drive.title = str(data["title"]).strip()[:180]
        if "description" in data:
            drive.description = str(data["description"]).strip()
        if "criteria" in data and isinstance(data["criteria"], list):
            drive.criteria.all().delete()
            for c in data["criteria"]:
                EligibilityCriterion.objects.create(
                    drive=drive,
                    criterion_type=str(c.get("criterion_type", "CGPA")).upper(),
                    operator=str(c.get("operator", "GTE")).upper(),
                    value=c.get("value", 0),
                    is_mandatory=bool(c.get("is_mandatory", True)),
                    group_name=str(c.get("group_name", "") or "").strip(),
                    description=str(c.get("description", "") or "").strip(),
                )
            drive.criteria_version += 1
            log_audit(request.user, "CRITERIA_EDIT", "PlacementDrive", drive.id, f"Updated criteria to v{drive.criteria_version}.", ip_address=get_client_ip(request))
        drive.save()
        return api_ok({"id": str(drive.id), "criteria_version": drive.criteria_version}, "Drive updated.")


class TPODrivePublishView(APIView):
    permission_classes = [IsTPO]

    def post(self, request, pk):
        drive = get_object_or_404(PlacementDrive, pk=pk)
        action = str((request.data or {}).get("action", "publish")).lower()
        mapping = {
            "publish": "PUBLISHED",
            "open": "REGISTRATION_OPEN",
            "close": "REGISTRATION_CLOSED",
            "start": "IN_PROGRESS",
            "complete": "COMPLETED",
            "cancel": "CANCELLED",
        }
        if action not in mapping:
            return api_error("Invalid action.")
        drive.status = mapping[action]
        drive.save(update_fields=["status", "updated_at"])
        log_audit(request.user, "DRIVE_STATUS", "PlacementDrive", drive.id, f"Drive status -> {drive.status}.", ip_address=get_client_ip(request))
        return api_ok({"id": str(drive.id), "status": drive.status}, f"Drive status updated to {drive.status}.")


class TPODriveResultsView(APIView):
    permission_classes = [IsTPO]

    @transaction.atomic
    def post(self, request, pk):
        drive = get_object_or_404(PlacementDrive, pk=pk)
        updates = (request.data or {}).get("results", [])
        if not isinstance(updates, list):
            return api_error("Provide results list.")
        saved = 0
        for item in updates:
            stage = DriveStage.objects.filter(id=item.get("stage_id"), drive=drive).first()
            if not stage:
                continue
            student_id = item.get("student_id")
            st_val = str(item.get("status", "PENDING")).upper()
            if st_val not in ("PENDING", "PASSED", "FAILED", "WITHDRAWN", "NOT_ATTEMPTED"):
                continue
            DriveStageResult.objects.update_or_create(
                stage=stage,
                student_id=student_id,
                defaults={
                    "status": st_val,
                    "score": Decimal(str(item["score"])) if item.get("score") not in (None, "") else None,
                    "remarks": str(item.get("remarks", "")).strip(),
                    "updated_by": request.user,
                },
            )
            saved += 1
        return api_ok({"updated": saved}, f"Updated {saved} stage result(s).")


class TPOTrainingRecommendationsView(APIView):
    permission_classes = [IsTPO]

    def get(self, request):
        recs = [
            {
                "id": r.id,
                "skill_name": r.skill.name if r.skill else None,
                "topic": r.topic,
                "reason": r.reason,
                "priority": r.priority,
                "affected_students": r.affected_students,
                "assessed_students": r.assessed_students,
                "gap_percentage": float(r.gap_percentage) if r.gap_percentage is not None else None,
                "source": r.source,
                "status": r.status,
                "suggested_activity": r.suggested_activity,
                "proposed_format": r.proposed_format,
                "suggested_by": r.submitted_by.full_name if r.submitted_by else "System Rule",
                "created_at": r.created_at.isoformat(),
            }
            for r in TrainingRecommendation.objects.select_related("skill", "submitted_by").order_by("-created_at")
        ]
        activities = [
            {
                "id": a.id,
                "recommendation_id": a.recommendation_id,
                "title": a.title,
                "scheduled_on": a.scheduled_on.isoformat() if a.scheduled_on else None,
                "batch_name": a.batch.batch_name if a.batch else "All batches",
                "status": a.status,
                "baseline_gap_percentage": float(a.baseline_gap_percentage) if a.baseline_gap_percentage is not None else None,
                "followup_gap_percentage": float(a.followup_gap_percentage) if a.followup_gap_percentage is not None else None,
            }
            for a in TrainingActivity.objects.select_related("batch").order_by("-created_at")
        ]
        return api_ok({"recommendations": recs, "activities": activities})


class TPOTrainingDecisionView(APIView):
    permission_classes = [IsTPO]

    @transaction.atomic
    def post(self, request, pk):
        rec = get_object_or_404(TrainingRecommendation, pk=pk)
        data = request.data or {}
        action = str(data.get("action", "")).lower()
        if action not in ("approve", "reject", "edit"):
            return api_error("Action must be approve, reject, or edit.")

        if data.get("topic"):
            rec.topic = str(data["topic"]).strip()[:180]
        if data.get("suggested_activity"):
            rec.suggested_activity = str(data["suggested_activity"]).strip()

        if action == "approve":
            rec.status = "APPROVED"
            rec.save()
            batch_id = data.get("batch_id")
            batch = AcademicBatch.objects.filter(id=batch_id).first() if batch_id else None
            TrainingActivity.objects.create(
                recommendation=rec,
                title=f"Training: {rec.topic}",
                batch=batch,
                scheduled_on=timezone.now().date() + timedelta(days=7),
                status="PLANNED",
                baseline_gap_percentage=rec.gap_percentage,
                created_by=request.user,
            )
            return api_ok({"id": rec.id, "status": rec.status}, "Recommendation approved and training activity scheduled.")
        if action == "reject":
            rec.status = "REJECTED"
            rec.save()
            return api_ok({"id": rec.id, "status": rec.status}, "Recommendation rejected.")

        rec.save()
        return api_ok({"id": rec.id, "status": rec.status}, "Recommendation updated.")


# ==================== FACULTY APIs (/api/v1/faculty/) ====================

class FacultyDashboardView(APIView):
    permission_classes = [IsFaculty]

    def get(self, request):
        fac = getattr(request.user, "faculty_profile", None)
        assignments = (
            list(FacultyBatchAssignment.objects.select_related("batch__department").filter(faculty=fac))
            if fac
            else []
        )
        if not assignments:
            return api_ok(
                {
                    "has_assigned_batches": False,
                    "message": "No batch assigned yet. Contact admin.",
                    "batches": [],
                    "student_count": 0,
                    "top_skill_gaps": [],
                    "suggestions": [],
                }
            )
        students_qs = students_in_scope(request.user)
        top_gaps, not_sharing = _compute_batch_skill_gaps(students_qs)
        suggestions = [
            {
                "id": r.id,
                "topic": r.topic,
                "priority": r.priority,
                "status": r.status,
                "created_at": r.created_at.isoformat(),
            }
            for r in TrainingRecommendation.objects.filter(submitted_by=request.user).order_by("-created_at")[:10]
        ]
        return api_ok(
            {
                "has_assigned_batches": True,
                "batches": [
                    {"id": a.batch_id, "batch_name": a.batch.batch_name, "department_code": a.batch.department.code}
                    for a in assignments
                ],
                "student_count": students_qs.count(),
                "not_sharing_assessment": not_sharing,
                "top_skill_gaps": top_gaps[:6],
                "suggestions": suggestions,
            }
        )


class FacultyBatchesView(APIView):
    permission_classes = [IsFaculty]

    def get(self, request):
        fac = getattr(request.user, "faculty_profile", None)
        assignments = (
            FacultyBatchAssignment.objects.select_related("batch__department").filter(faculty=fac)
            if fac
            else []
        )
        rows = [
            {
                "id": a.batch_id,
                "batch_name": a.batch.batch_name,
                "department_code": a.batch.department.code,
                "graduation_year": a.batch.graduation_year,
            }
            for a in assignments
        ]
        return api_ok({"results": rows})


class FacultyStudentsView(APIView):
    permission_classes = [IsFaculty]

    def get(self, request):
        batch_id = request.query_params.get("batch_id")
        fac = getattr(request.user, "faculty_profile", None)
        if batch_id and str(batch_id).isdigit() and fac:
            allowed_batches = set(fac.batch_assignments.values_list("batch_id", flat=True))
            if int(batch_id) not in allowed_batches:
                return api_error("You do not have access to this batch.", status_code=status.HTTP_403_FORBIDDEN)
        qs = _apply_filters(request, students_in_scope(request.user))
        rows = _scoped_rows(request.user, qs)
        return api_ok({"results": rows})


class FacultyProgressView(APIView):
    permission_classes = [IsFaculty]

    def get(self, request):
        qs = students_in_scope(request.user)
        students = preload_privacy(list(qs))
        shared_rm = [s for s in students if has_privacy_grant(s, "ROADMAP")]
        roadmaps = latest_per_student(Roadmap.objects.filter(status="ACTIVE"), shared_rm, "generated_at")
        prog_vals = []
        for s in shared_rm:
            rm = roadmaps.get(s.id)
            if rm:
                prog_vals.append(float(rm.progress_percentage))
        avg_prog = round(sum(prog_vals) / len(prog_vals), 1) if prog_vals else None
        return api_ok(
            {
                "total_students": len(students),
                "sharing_roadmap_count": len(shared_rm),
                "avg_roadmap_progress": avg_prog,
            }
        )


class FacultySkillGapsView(APIView):
    permission_classes = [IsFaculty]

    def get(self, request):
        qs = _apply_filters(request, students_in_scope(request.user))
        gaps, not_sharing = _compute_batch_skill_gaps(qs)
        return api_ok({"skills": gaps, "not_sharing_count": not_sharing, "total_in_scope": qs.count()})


class FacultyTrainingSuggestionsView(APIView):
    permission_classes = [IsFaculty]

    def get(self, request):
        rows = [
            {
                "id": r.id,
                "skill_name": r.skill.name if r.skill else None,
                "topic": r.topic,
                "reason": r.reason,
                "proposed_format": r.proposed_format,
                "priority": r.priority,
                "status": r.status,
                "created_at": r.created_at.isoformat(),
            }
            for r in TrainingRecommendation.objects.select_related("skill").filter(submitted_by=request.user).order_by("-created_at")
        ]
        skills = list(Skill.objects.filter(is_active=True).order_by("name").values("id", "name"))
        return api_ok({"results": rows, "skills": skills})

    def post(self, request):
        data = request.data or {}
        topic = str(data.get("topic", "")).strip()
        reason = str(data.get("reason", "")).strip()
        if not topic or not reason:
            return api_error("Topic and reason are required.")
        skill_id = data.get("skill_id")
        skill = Skill.objects.filter(id=skill_id).first() if skill_id else None
        rec = TrainingRecommendation.objects.create(
            skill=skill,
            topic=topic[:180],
            reason=reason,
            proposed_format=str(data.get("proposed_format", "Workshop")).strip()[:80],
            priority=str(data.get("priority", "MEDIUM")).upper() if str(data.get("priority", "")).upper() in ("HIGH", "MEDIUM") else "MEDIUM",
            source="FACULTY",
            status="SUGGESTED",
            suggested_activity=str(data.get("suggested_activity", "")).strip(),
            submitted_by=request.user,
        )
        return api_ok({"id": rec.id, "status": rec.status}, "Training suggestion sent to TPO.", status_code=status.HTTP_201_CREATED)
