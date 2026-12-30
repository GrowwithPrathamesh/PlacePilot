"""Placement drives and deterministic eligibility checker DRF views."""

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.views import APIView

from apps.accounts.models import BranchAlias
from apps.accounts.permissions import IsActiveUser, IsStudent
from apps.core.responses import api_error, api_ok
from apps.privacy.scope import has_privacy_grant
from apps.students.models import StudentProfile

from .eligibility import evaluate_eligibility, normalize_branch
from .models import DriveApplication, EligibilityResult, PlacementDrive


def branch_alias_map() -> dict:
    return {a.alias: a.department.code for a in BranchAlias.objects.select_related("department")}


def _resolve_branch(sp: StudentProfile, alias_map: dict | None = None) -> str | None:
    raw = (sp.department.code or "").strip().upper()
    if alias_map is None:
        alias_map = branch_alias_map()
    if raw in alias_map:
        return alias_map[raw]
    return normalize_branch(raw) or raw or None


def build_student_facts(sp: StudentProfile, alias_map: dict | None = None) -> dict:
    return {
        "CGPA": float(sp.cgpa) if sp.cgpa is not None else None,
        "TENTH": float(sp.tenth_percentage) if sp.tenth_percentage is not None else None,
        "TWELFTH": float(sp.twelfth_percentage) if sp.twelfth_percentage is not None else None,
        "DIPLOMA": float(sp.diploma_percentage) if sp.diploma_percentage is not None else None,
        "ACTIVE_BACKLOGS": sp.active_backlogs,
        "TOTAL_BACKLOGS": sp.total_backlogs,
        "BRANCH": _resolve_branch(sp, alias_map),
        "GRAD_YEAR": sp.graduation_year,
    }


def _drive_criteria_dicts(drive: PlacementDrive) -> list[dict]:
    return [
        {
            "type": c.criterion_type,
            "op": c.operator,
            "value": c.value,
            "mandatory": c.is_mandatory,
            "group": c.group_name or None,
            "description": c.description,
        }
        for c in drive.criteria.all().order_by("id")
    ]


def _serialize_drive(drive: PlacementDrive, student: StudentProfile | None = None) -> dict:
    app = None
    last_elig = None
    if student:
        app = DriveApplication.objects.filter(drive=drive, student=student).first()
        last_elig = EligibilityResult.objects.filter(drive=drive, student=student).order_by("-checked_at").first()
    return {
        "id": str(drive.id),
        "company_id": drive.company_id,
        "company_name": drive.company.name,
        "job_role_id": drive.job_role_id,
        "job_role_title": drive.job_role.title,
        "title": drive.title,
        "description": drive.description,
        "drive_date": drive.drive_date.isoformat(),
        "application_deadline": drive.application_deadline.isoformat(),
        "status": drive.status,
        "criteria_version": drive.criteria_version,
        "is_demo": drive.is_demo,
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
            for c in drive.criteria.all().order_by("id")
        ],
        "stages": [
            {"id": s.id, "name": s.name, "sequence_number": s.sequence_number}
            for s in drive.stages.all().order_by("sequence_number")
        ],
        "applied": bool(app and app.application_status == "APPLIED"),
        "application_status": app.application_status if app else None,
        "last_eligibility": (
            {
                "overall": last_elig.overall,
                "criteria_version": last_elig.criteria_version,
                "checked_at": last_elig.checked_at.isoformat(),
            }
            if last_elig
            else None
        ),
        "disclaimer": "Final eligibility is subject to official company and college verification.",
    }


class DriveListView(APIView):
    permission_classes = [IsActiveUser]

    def get(self, request):
        student = getattr(request.user, "student_profile", None) if request.user.role == "STUDENT" else None
        qs = PlacementDrive.objects.select_related("company", "job_role").prefetch_related("criteria", "stages").order_by("drive_date")
        if request.user.role == "STUDENT":
            qs = qs.exclude(status="DRAFT")
        return api_ok({"results": [_serialize_drive(d, student) for d in qs]})


class MyApplicationsView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        sp = request.user.student_profile
        apps = DriveApplication.objects.select_related("drive__company", "drive__job_role").filter(student=sp).order_by("-applied_at")
        rows = [
            {
                "id": a.id,
                "drive_id": str(a.drive_id),
                "drive_title": a.drive.title,
                "company_name": a.drive.company.name,
                "job_role_title": a.drive.job_role.title,
                "application_status": a.application_status,
                "applied_at": a.applied_at.isoformat(),
                "drive_status": a.drive.status,
            }
            for a in apps
        ]
        return api_ok({"results": rows})


class DriveDetailView(APIView):
    permission_classes = [IsActiveUser]

    def get(self, request, pk):
        student = getattr(request.user, "student_profile", None) if request.user.role == "STUDENT" else None
        qs = PlacementDrive.objects.select_related("company", "job_role").prefetch_related("criteria", "stages")
        if request.user.role == "STUDENT":
            qs = qs.exclude(status="DRAFT")
        drive = get_object_or_404(qs, pk=pk)
        return api_ok({"drive": _serialize_drive(drive, student)})


class DriveCheckEligibilityView(APIView):
    permission_classes = [IsStudent]

    def post(self, request, pk):
        sp = request.user.student_profile
        drive = get_object_or_404(PlacementDrive.objects.prefetch_related("criteria"), pk=pk)
        if drive.status == "DRAFT":
            return api_error("Drive is not published yet.", status_code=status.HTTP_404_NOT_FOUND)

        facts = build_student_facts(sp)
        res = evaluate_eligibility(_drive_criteria_dicts(drive), facts)
        # Append-only eligibility history record (BR-15)
        saved = EligibilityResult.objects.create(
            student=sp,
            drive=drive,
            overall=res["overall"],
            details=res["criteria"],
            criteria_version=drive.criteria_version,
        )
        return api_ok(
            {
                "result_id": saved.id,
                "overall": res["overall"],
                "criteria_version": drive.criteria_version,
                "criteria": res["criteria"],
                "checked_at": saved.checked_at.isoformat(),
                "disclaimer": "Final eligibility is subject to official company and college verification.",
            }
        )


class DriveApplyView(APIView):
    permission_classes = [IsStudent]

    def post(self, request, pk):
        sp = request.user.student_profile
        drive = get_object_or_404(PlacementDrive.objects.prefetch_related("criteria"), pk=pk)
        if drive.status not in ("PUBLISHED", "REGISTRATION_OPEN"):
            return api_error("Registration is not open for this drive.", status_code=status.HTTP_409_CONFLICT)
        if timezone.now() > drive.application_deadline:
            return api_error("Application deadline has passed.", status_code=status.HTTP_409_CONFLICT)

        #: Academic sharing must be ON to apply
        if not has_privacy_grant(sp, "ACADEMIC"):
            return api_error(
                "Please enable Academic Marks sharing in Privacy Settings before applying so the TPO can verify your eligibility.",
                {"privacy_required": "ACADEMIC"},
                status_code=status.HTTP_403_FORBIDDEN,
            )

        existing = DriveApplication.objects.filter(drive=drive, student=sp, application_status="APPLIED").first()
        if existing:
            return api_error("You have already applied to this drive.", status_code=status.HTTP_409_CONFLICT)

        facts = build_student_facts(sp)
        res = evaluate_eligibility(_drive_criteria_dicts(drive), facts)
        EligibilityResult.objects.create(
            student=sp,
            drive=drive,
            overall=res["overall"],
            details=res["criteria"],
            criteria_version=drive.criteria_version,
        )
        if res["overall"] not in ("ELIGIBLE", "CONDITIONALLY_ELIGIBLE"):
            return api_error(
                f"Cannot apply while status is {res['overall'].replace('_', ' ').title()}.",
                {"overall": res["overall"], "criteria": res["criteria"]},
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        app, _ = DriveApplication.objects.update_or_create(
            drive=drive,
            student=sp,
            defaults={"application_status": "APPLIED"},
        )
        return api_ok(
            {"application_id": app.id, "drive_id": str(drive.id), "status": app.application_status},
            "Successfully applied to the placement drive.",
            status_code=status.HTTP_201_CREATED,
        )
