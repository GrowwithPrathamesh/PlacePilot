"""Authentication and Admin Management DRF views."""

from django.contrib.auth import authenticate, login, logout
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import permissions, status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from apps.core.config_service import get_all_config, set_config
from apps.core.models import AIFeedbackReport, AIRequestLog, SystemConfig
from apps.core.responses import api_error, api_ok
from apps.privacy.scope import ensure_default_privacy_rows
from apps.skills.models import JobRole, RoleSkill, Skill
from apps.students.models import Notification, StudentProfile

from .audit import log_audit
from .models import (
    AcademicBatch,
    AuditLog,
    BranchAlias,
    Department,
    FacultyBatchAssignment,
    FacultyProfile,
    TPOProfile,
    User,
)
from .permissions import IsAdminRole
from .security import (
    create_password_reset_token,
    get_client_ip,
    is_login_locked,
    record_login_attempt,
    verify_and_consume_reset_token,
)


class LoginRateThrottle(AnonRateThrottle):
    scope = "login"


def _role_redirect(role: str) -> str:
    return {
        "STUDENT": "/student/dashboard",
        "TPO": "/tpo/dashboard",
        "FACULTY": "/faculty/dashboard",
        "ADMIN": "/manage/dashboard",
    }.get(role, "/login")


def _serialize_user(user: User) -> dict:
    dept = None
    batch = None
    enrollment_number = None
    employee_id = None
    if user.role == "STUDENT":
        sp = getattr(user, "student_profile", None)
        if sp:
            dept = {"id": sp.department_id, "code": sp.department.code, "name": sp.department.name}
            if sp.batch:
                batch = {"id": sp.batch_id, "batch_name": sp.batch.batch_name}
            enrollment_number = sp.enrollment_number
    elif user.role == "FACULTY":
        fp = getattr(user, "faculty_profile", None)
        if fp:
            employee_id = fp.employee_id
            if fp.department:
                dept = {"id": fp.department_id, "code": fp.department.code, "name": fp.department.name}
    elif user.role == "TPO":
        tp = getattr(user, "tpo_profile", None)
        if tp:
            employee_id = tp.employee_id
            if tp.department:
                dept = {"id": tp.department_id, "code": tp.department.code, "name": tp.department.name}
    return {
        "id": str(user.id),
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "full_name": user.full_name,
        "role": user.role,
        "account_status": user.account_status,
        "rejection_reason": user.rejection_reason,
        "department": dept,
        "batch": batch,
        "enrollment_number": enrollment_number,
        "employee_id": employee_id,
        "is_demo": user.is_demo,
        "created_at": user.created_at.isoformat(),
        "last_login": user.last_login.isoformat() if user.last_login else None,
    }


@ensure_csrf_cookie
@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def csrf_view(request):
    return api_ok({"csrf": True}, "CSRF cookie set.")


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def public_departments_view(request):
    depts = list(
        Department.objects.filter(is_active=True).order_by("code").values("id", "code", "name")
    )
    batches = list(
        AcademicBatch.objects.filter(is_active=True)
        .select_related("department")
        .order_by("department__code", "graduation_year")
        .values("id", "department_id", "department__code", "batch_name", "admission_year", "graduation_year")
    )
    return api_ok({"departments": depts, "batches": batches})


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
@throttle_classes([LoginRateThrottle])
@transaction.atomic
def register_view(request):
    data = request.data or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    confirm_password = str(data.get("confirm_password", password))
    first_name = str(data.get("first_name", "")).strip()
    last_name = str(data.get("last_name", "")).strip()
    role = str(data.get("role", "STUDENT")).strip().upper()

    if role not in ("STUDENT", "FACULTY", "TPO"):
        return api_error("Invalid role selection. Admin accounts cannot self-register.", {"role": ["Must be STUDENT, FACULTY, or TPO."]})
    if not email or "@" not in email:
        return api_error("Enter a valid email address.", {"email": ["Valid email required."]})
    if User.objects.filter(email=email).exists():
        return api_error("An account with this email already exists.", {"email": ["Email already registered."]}, status_code=status.HTTP_409_CONFLICT)
    if not first_name:
        return api_error("First name is required.", {"first_name": ["Required."]})
    if len(password) < 8 or password.isdigit():
        return api_error("Password must be at least 8 characters and not purely numeric.", {"password": ["Weak password."]})
    if password != confirm_password:
        return api_error("Passwords do not match.", {"confirm_password": ["Does not match password."]})

    dept_id = data.get("department_id")
    dept = Department.objects.filter(id=dept_id, is_active=True).first() if dept_id else None
    if role == "STUDENT" and not dept:
        dept = Department.objects.filter(code="CSE").first() or Department.objects.first()
        if not dept:
            return api_error("No department configured. Contact admin.")

    user = User.objects.create_user(
        email=email,
        password=password,
        first_name=first_name,
        last_name=last_name,
        role=role,
        account_status="PENDING",
    )

    if role == "STUDENT":
        enrollment = str(data.get("enrollment_number", "")).strip().upper()
        if not enrollment:
            return api_error("Enrollment number is required for students.", {"enrollment_number": ["Required."]})
        if StudentProfile.objects.filter(enrollment_number=enrollment).exists():
            user.delete()
            return api_error("Enrollment number already registered.", {"enrollment_number": ["Already exists."]}, status_code=status.HTTP_409_CONFLICT)
        now_year = timezone.now().year
        try:
            grad_year = int(data.get("graduation_year", now_year + 1))
            curr_year = int(data.get("current_year", 3))
        except (TypeError, ValueError):
            grad_year = now_year + 1
            curr_year = 3
        batch, _ = AcademicBatch.objects.get_or_create(
            department=dept, graduation_year=grad_year,
            defaults={"batch_name": f"{dept.code} {grad_year}", "admission_year": grad_year - 4, "is_active": True},
        )
        sp = StudentProfile.objects.create(
            user=user,
            department=dept,
            batch=batch,
            enrollment_number=enrollment,
            college_name=str(data.get("college_name", "")).strip(),
            program=str(data.get("program", "B.Tech")).strip() or "B.Tech",
            current_year=max(1, min(6, curr_year)),
            graduation_year=grad_year,
        )
        ensure_default_privacy_rows(sp)
    elif role == "FACULTY":
        emp_id = str(data.get("employee_id", "")).strip().upper() or f"FAC-{str(user.id)[:8].upper()}"
        FacultyProfile.objects.create(
            user=user,
            employee_id=emp_id,
            designation=str(data.get("designation", "Assistant Professor")).strip(),
            department=dept,
        )
    elif role == "TPO":
        emp_id = str(data.get("employee_id", "")).strip().upper() or f"TPO-{str(user.id)[:8].upper()}"
        TPOProfile.objects.create(
            user=user,
            employee_id=emp_id,
            designation=str(data.get("designation", "Training & Placement Officer")).strip(),
            department=None,          # one TPO looks after the whole college
        )

    log_audit(user, "REGISTER_ACCOUNT", "User", user.id, f"Registered {role} account (PENDING).", ip_address=get_client_ip(request))
    return api_ok(
        {"user": _serialize_user(user), "redirect": "/pending"},
        "Account created and awaiting admin approval.",
        status_code=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
@throttle_classes([LoginRateThrottle])
def login_view(request):
    data = request.data or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    ip = get_client_ip(request)

    locked, remaining = is_login_locked(email)
    if locked:
        mins = max(1, (remaining + 59) // 60)
        return api_error(
            f"Too many failed login attempts. Try again in {mins} minute(s).",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    user = authenticate(request, username=email, password=password)
    if user is None:
        record_login_attempt(email, False, ip)
        return api_error("Invalid email or password.", status_code=status.HTTP_401_UNAUTHORIZED)

    if user.account_status in ("REJECTED", "SUSPENDED"):
        record_login_attempt(email, False, ip)
        reason = user.rejection_reason or "Please contact your college administrator."
        return api_error(
            f"Your account is {user.account_status.lower()}. {reason}",
            {"account_status": user.account_status, "rejection_reason": reason},
            status_code=status.HTTP_403_FORBIDDEN,
        )

    record_login_attempt(email, True, ip)
    login(request, user)
    if user.account_status == "PENDING":
        return api_ok(
            {"user": _serialize_user(user), "account_status": "PENDING", "redirect": "/pending"},
            "Your account is awaiting admin approval.",
        )

    return api_ok(
        {
            "user": _serialize_user(user),
            "role": user.role,
            "account_status": user.account_status,
            "redirect": _role_redirect(user.role),
        },
        "Logged in successfully.",
    )


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def logout_view(request):
    logout(request)  # flushes the server-side session
    response = api_ok({}, "Logged out successfully.")
    response.delete_cookie("sessionid")
    response.delete_cookie("csrftoken")
    return response


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def me_view(request):
    return api_ok({"user": _serialize_user(request.user), "redirect": "/pending" if request.user.account_status == "PENDING" else _role_redirect(request.user.role)})


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def forgot_password_view(request):
    email = str((request.data or {}).get("email", "")).strip().lower()
    user = User.objects.filter(email=email).first()
    if user:
        token = create_password_reset_token(user)
        # Console-only dev link log (never leaks token in HTTP response)
        print(f"[PlacePilot Email Console] Password reset link for {email}: /forgot-password?token={token}")
    return api_ok({}, "If that email is registered, a password reset link has been generated.")


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def reset_password_view(request):
    data = request.data or {}
    token = str(data.get("token", "")).strip()
    new_password = str(data.get("new_password", ""))
    if len(new_password) < 8 or new_password.isdigit():
        return api_error("Password must be at least 8 characters and not purely numeric.")
    user = verify_and_consume_reset_token(token)
    if not user:
        return api_error("Invalid or expired password reset token.")
    user.set_password(new_password)
    user.save(update_fields=["password", "updated_at"])
    log_audit(user, "PASSWORD_RESET", "User", user.id, "Password reset using token.", ip_address=get_client_ip(request))
    return api_ok({}, "Password updated. You can now sign in.")


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def change_password_view(request):
    data = request.data or {}
    current_password = str(data.get("current_password", ""))
    new_password = str(data.get("new_password", ""))
    if not request.user.check_password(current_password):
        return api_error("Current password is incorrect.")
    if len(new_password) < 8 or new_password.isdigit():
        return api_error("New password must be at least 8 characters and not purely numeric.")
    request.user.set_password(new_password)
    request.user.save(update_fields=["password", "updated_at"])
    log_audit(request.user, "PASSWORD_CHANGE", "User", request.user.id, "User changed password.", ip_address=get_client_ip(request))
    return api_ok({}, "Password changed successfully.")


# ==================== ADMIN MANAGEMENT APIs (/api/v1/manage/) ====================

class AdminDashboardView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        counts = User.objects.aggregate(
            total=Count("id"),
            pending=Count("id", filter=Q(account_status="PENDING")),
            active=Count("id", filter=Q(account_status="ACTIVE")),
            students=Count("id", filter=Q(role="STUDENT")),
            faculty=Count("id", filter=Q(role="FACULTY")),
            tpos=Count("id", filter=Q(role="TPO")),
            suspended=Count("id", filter=Q(account_status="SUSPENDED")),
        )
        ai_stats = AIRequestLog.objects.aggregate(
            total=Count("id"),
            fallbacks=Count("id", filter=Q(status="FALLBACK")),
            errors=Count("id", filter=Q(status="ERROR")),
        )
        recent_logs = [
            {
                "id": log.id,
                "actor": log.actor.full_name if log.actor else "System",
                "action": log.action,
                "entity_type": log.entity_type,
                "description": log.description,
                "timestamp": log.timestamp.isoformat(),
            }
            for log in AuditLog.objects.select_related("actor").order_by("-timestamp")[:10]
        ]
        return api_ok(
            {
                "users": counts,
                "master_data": {
                    "departments": Department.objects.count(),
                    "batches": AcademicBatch.objects.count(),
                    "skills": Skill.objects.count(),
                    "job_roles": JobRole.objects.count(),
                    "branch_aliases": BranchAlias.objects.count(),
                },
                "ai_health": ai_stats,
                "open_ai_feedback": AIFeedbackReport.objects.count(),
                "recent_audit_logs": recent_logs,
            }
        )


class PendingUsersView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        users = User.objects.filter(account_status="PENDING").select_related("student_profile__department", "student_profile__batch", "faculty_profile__department", "tpo_profile__department").order_by("-created_at")
        return api_ok({"results": [_serialize_user(u) for u in users]})


class ManageUsersListView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        qs = User.objects.all().select_related("student_profile__department", "student_profile__batch", "faculty_profile__department", "tpo_profile__department").order_by("-created_at")
        role = request.query_params.get("role")
        status_filter = request.query_params.get("status")
        q = (request.query_params.get("q") or "").strip()
        if role:
            qs = qs.filter(role=role.upper())
        if status_filter:
            qs = qs.filter(account_status=status_filter.upper())
        if q:
            qs = qs.filter(Q(email__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q))
        return api_ok({"results": [_serialize_user(u) for u in qs[:200]]})


@api_view(["POST"])
@permission_classes([IsAdminRole])
def verify_user_view(request, pk):
    target = get_object_or_404(User, pk=pk)
    before = {"account_status": target.account_status}
    target.account_status = "ACTIVE"
    target.is_active = True
    target.rejection_reason = ""
    target.verified_by = request.user
    target.verified_at = timezone.now()
    target.save()
    Notification.objects.create(
        user=target,
        title="Account Approved",
        body="Your PlacePilot account has been verified by the administrator. Welcome aboard!",
    )
    sp = getattr(target, "student_profile", None)
    if sp and sp.batch_id is None and sp.department_id and sp.graduation_year:
        sp.batch, _ = AcademicBatch.objects.get_or_create(
            department=sp.department, graduation_year=sp.graduation_year,
            defaults={"batch_name": f"{sp.department.code} {sp.graduation_year}", "admission_year": sp.graduation_year - 4, "is_active": True},
        )
        sp.save(update_fields=["batch", "updated_at"])
    log_audit(request.user, "VERIFY_USER", "User", target.id, f"Approved {target.email}.", before=before, after={"account_status": "ACTIVE"}, ip_address=get_client_ip(request))
    return api_ok({"user": _serialize_user(target)}, "User verified and activated.")


@api_view(["PATCH", "POST"])
@permission_classes([IsAdminRole])
def change_student_batch_view(request, pk):
    """Admin moves a student to another batch (also updates the student's graduation year to match)."""
    target = get_object_or_404(User, pk=pk, role="STUDENT")
    sp = get_object_or_404(StudentProfile, user=target)
    batch = get_object_or_404(AcademicBatch, pk=(request.data or {}).get("batch_id"))
    before = {"batch": sp.batch.batch_name if sp.batch else None}
    sp.batch = batch
    sp.department = batch.department
    sp.graduation_year = batch.graduation_year
    sp.save(update_fields=["batch", "department", "graduation_year", "updated_at"])
    Notification.objects.create(user=target, title="Batch updated",
                                body=f"The administrator moved you to batch {batch.batch_name}.")
    log_audit(request.user, "STUDENT_BATCH_CHANGE", "StudentProfile", sp.id,
              f"Moved {target.email} to {batch.batch_name}.", before=before,
              after={"batch": batch.batch_name}, ip_address=get_client_ip(request))
    return api_ok({"user": _serialize_user(target)}, f"Student moved to {batch.batch_name}.")


@api_view(["POST"])
@permission_classes([IsAdminRole])
def reject_user_view(request, pk):
    target = get_object_or_404(User, pk=pk)
    reason = str((request.data or {}).get("reason", "")).strip()
    if not reason:
        return api_error("A rejection reason is required.", {"reason": ["Required."]})
    before = {"account_status": target.account_status}
    target.account_status = "REJECTED"
    target.rejection_reason = reason
    target.is_active = False
    target.verified_by = request.user
    target.verified_at = timezone.now()
    target.save()
    log_audit(request.user, "REJECT_USER", "User", target.id, f"Rejected {target.email}: {reason}", before=before, after={"account_status": "REJECTED", "rejection_reason": reason}, ip_address=get_client_ip(request))
    return api_ok({"user": _serialize_user(target)}, "User rejected.")


@api_view(["PATCH"])
@permission_classes([IsAdminRole])
def update_user_status_view(request, pk):
    target = get_object_or_404(User, pk=pk)
    data = request.data or {}
    before = {"account_status": target.account_status, "role": target.role}
    new_status = data.get("account_status")
    new_role = data.get("role")

    if new_role and new_role.upper() != target.role:
        if target.id == request.user.id:
            return api_error("You cannot change your own role.", status_code=status.HTTP_403_FORBIDDEN)
        if new_role.upper() not in ("STUDENT", "TPO", "FACULTY", "ADMIN"):
            return api_error("Invalid role.")
        target.role = new_role.upper()
        target.is_staff = target.role == "ADMIN"

    if new_status:
        ns = new_status.upper()
        if ns not in ("ACTIVE", "SUSPENDED", "PENDING", "REJECTED"):
            return api_error("Invalid account status.")
        if target.id == request.user.id and ns == "SUSPENDED":
            return api_error("You cannot suspend your own account.")
        target.account_status = ns
        target.is_active = ns in ("ACTIVE", "PENDING")
        if data.get("reason"):
            target.rejection_reason = str(data.get("reason")).strip()

    target.save()
    after = {"account_status": target.account_status, "role": target.role}
    action = "ROLE_CHANGE" if before["role"] != after["role"] else "USER_STATUS_CHANGE"
    log_audit(request.user, action, "User", target.id, f"Updated {target.email}.", before=before, after=after, ip_address=get_client_ip(request))
    return api_ok({"user": _serialize_user(target)}, "User updated.")


class DepartmentsManageView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        return api_ok({"results": list(Department.objects.order_by("code").values("id", "code", "name", "is_active"))})

    def post(self, request):
        code = str(request.data.get("code", "")).strip().upper()
        name = str(request.data.get("name", "")).strip()
        if not code or not name:
            return api_error("Code and name are required.")
        dept, created = Department.objects.get_or_create(code=code, defaults={"name": name, "is_active": True})
        if not created:
            dept.name = name
            dept.is_active = bool(request.data.get("is_active", True))
            dept.save()
        log_audit(request.user, "DEPT_SAVE", "Department", dept.id, f"Saved department {dept.code}.", ip_address=get_client_ip(request))
        return api_ok({"department": {"id": dept.id, "code": dept.code, "name": dept.name, "is_active": dept.is_active}}, "Department saved.", status_code=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class BatchesManageView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        rows = [
            {
                "id": b.id,
                "department_id": b.department_id,
                "department_code": b.department.code,
                "batch_name": b.batch_name,
                "admission_year": b.admission_year,
                "graduation_year": b.graduation_year,
                "is_active": b.is_active,
            }
            for b in AcademicBatch.objects.select_related("department").order_by("department__code", "-graduation_year")
        ]
        return api_ok({"results": rows})

    def post(self, request):
        dept = get_object_or_404(Department, pk=request.data.get("department_id"))
        try:
            adm = int(request.data.get("admission_year"))
            grad = int(request.data.get("graduation_year"))
        except (TypeError, ValueError):
            return api_error("Admission and graduation years must be integers.")
        name = str(request.data.get("batch_name", f"{dept.code} {grad}")).strip()
        batch, created = AcademicBatch.objects.get_or_create(
            department=dept,
            graduation_year=grad,
            defaults={"batch_name": name, "admission_year": adm, "is_active": True},
        )
        if not created:
            batch.batch_name = name
            batch.admission_year = adm
            batch.save()
        StudentProfile.objects.filter(department=dept, graduation_year=grad, batch__isnull=True).update(batch=batch)
        log_audit(request.user, "BATCH_SAVE", "AcademicBatch", batch.id, f"Saved batch {batch.batch_name}.", ip_address=get_client_ip(request))
        return api_ok({"id": batch.id, "batch_name": batch.batch_name}, "Batch saved.", status_code=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class FacultyAssignmentsManageView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        faculty = [
            {
                "id": str(fp.id),
                "user_id": str(fp.user_id),
                "name": fp.user.full_name,
                "email": fp.user.email,
                "employee_id": fp.employee_id,
                "department_code": fp.department.code if fp.department else None,
            }
            for fp in FacultyProfile.objects.select_related("user", "department")
        ]
        assignments = [
            {
                "id": a.id,
                "faculty_id": str(a.faculty_id),
                "faculty_name": a.faculty.user.full_name,
                "batch_id": a.batch_id,
                "batch_name": a.batch.batch_name,
                "assigned_at": a.assigned_at.isoformat(),
            }
            for a in FacultyBatchAssignment.objects.select_related("faculty__user", "batch").order_by("-assigned_at")
        ]
        return api_ok({"faculty": faculty, "assignments": assignments})

    def post(self, request):
        fp = get_object_or_404(FacultyProfile, pk=request.data.get("faculty_id"))
        batch = get_object_or_404(AcademicBatch, pk=request.data.get("batch_id"))
        obj, created = FacultyBatchAssignment.objects.get_or_create(faculty=fp, batch=batch)
        log_audit(request.user, "FACULTY_ASSIGN", "FacultyBatchAssignment", obj.id, f"Assigned {fp.user.full_name} to {batch.batch_name}.", ip_address=get_client_ip(request))
        return api_ok({"id": obj.id, "batch_name": batch.batch_name}, "Batch assigned.", status_code=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    def delete(self, request):
        aid = request.query_params.get("id") or request.data.get("id")
        obj = get_object_or_404(FacultyBatchAssignment, pk=aid)
        obj.delete()
        return api_ok({}, "Assignment removed.")


class SkillsManageView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        return api_ok({"results": list(Skill.objects.order_by("category", "name").values("id", "name", "slug", "category", "description", "is_active"))})

    def post(self, request):
        from django.utils.text import slugify

        name = str(request.data.get("name", "")).strip()
        category = str(request.data.get("category", "PROGRAMMING")).upper()
        if not name:
            return api_error("Skill name is required.")
        skill, created = Skill.objects.get_or_create(
            slug=slugify(name),
            defaults={
                "name": name,
                "category": category,
                "description": str(request.data.get("description", "")).strip(),
                "is_active": True,
            },
        )
        if not created:
            skill.name = name
            skill.category = category
            skill.description = str(request.data.get("description", skill.description)).strip()
            skill.is_active = bool(request.data.get("is_active", True))
            skill.save()
        log_audit(request.user, "SKILL_SAVE", "Skill", skill.id, f"Saved skill {skill.name}.", ip_address=get_client_ip(request))
        return api_ok({"id": skill.id, "name": skill.name}, "Skill saved.", status_code=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class JobRolesManageView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        roles = []
        for r in JobRole.objects.order_by("title"):
            roles.append(
                {
                    "id": r.id,
                    "title": r.title,
                    "slug": r.slug,
                    "domain": r.domain,
                    "description": r.description,
                    "is_active": r.is_active,
                    "skill_count": r.role_skills.count(),
                }
            )
        return api_ok({"results": roles})

    def post(self, request):
        from django.utils.text import slugify

        title = str(request.data.get("title", "")).strip()
        if not title:
            return api_error("Role title is required.")
        role, created = JobRole.objects.get_or_create(
            slug=slugify(title),
            defaults={
                "title": title,
                "domain": str(request.data.get("domain", "Engineering")).strip(),
                "description": str(request.data.get("description", "")).strip(),
                "is_active": True,
            },
        )
        if not created:
            role.title = title
            role.domain = str(request.data.get("domain", role.domain)).strip()
            role.description = str(request.data.get("description", role.description)).strip()
            role.is_active = bool(request.data.get("is_active", True))
            role.save()
        log_audit(request.user, "ROLE_SAVE", "JobRole", role.id, f"Saved job role {role.title}.", ip_address=get_client_ip(request))
        return api_ok({"id": role.id, "title": role.title}, "Job role saved.", status_code=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class RoleSkillsManageView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        role_id = request.query_params.get("job_role_id")
        qs = RoleSkill.objects.select_related("job_role", "skill")
        if role_id:
            qs = qs.filter(job_role_id=role_id)
        rows = [
            {
                "id": rs.id,
                "job_role_id": rs.job_role_id,
                "job_role_title": rs.job_role.title,
                "skill_id": rs.skill_id,
                "skill_name": rs.skill.name,
                "required_level": rs.required_level,
                "importance": rs.importance,
                "is_mandatory": rs.is_mandatory,
            }
            for rs in qs.order_by("job_role__title", "-is_mandatory", "-importance")
        ]
        return api_ok({"results": rows})

    def post(self, request):
        role = get_object_or_404(JobRole, pk=request.data.get("job_role_id"))
        skill = get_object_or_404(Skill, pk=request.data.get("skill_id"))
        try:
            req_lvl = max(1, min(5, int(request.data.get("required_level", 3))))
            imp = max(1, min(3, int(request.data.get("importance", 2))))
        except (TypeError, ValueError):
            return api_error("Levels must be valid integers.")
        is_mandatory = bool(request.data.get("is_mandatory", True))
        rs, created = RoleSkill.objects.update_or_create(
            job_role=role,
            skill=skill,
            defaults={"required_level": req_lvl, "importance": imp, "is_mandatory": is_mandatory},
        )
        return api_ok({"id": rs.id}, "Role skill updated.", status_code=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class BranchAliasesManageView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        rows = [
            {
                "id": ba.id,
                "alias": ba.alias,
                "department_id": ba.department_id,
                "department_code": ba.department.code,
            }
            for ba in BranchAlias.objects.select_related("department").order_by("alias")
        ]
        return api_ok({"results": rows})

    def post(self, request):
        alias = str(request.data.get("alias", "")).strip().upper()
        dept = get_object_or_404(Department, pk=request.data.get("department_id"))
        if not alias:
            return api_error("Alias is required.")
        ba, created = BranchAlias.objects.update_or_create(alias=alias, defaults={"department": dept})
        log_audit(request.user, "ALIAS_SAVE", "BranchAlias", ba.id, f"Mapped '{alias}' -> {dept.code}.", ip_address=get_client_ip(request))
        return api_ok({"id": ba.id, "alias": ba.alias, "department_code": dept.code}, "Alias saved.", status_code=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    def delete(self, request):
        aid = request.query_params.get("id") or request.data.get("id")
        ba = get_object_or_404(BranchAlias, pk=aid)
        ba.delete()
        return api_ok({}, "Alias deleted.")


class SystemConfigManageView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        return api_ok({"config": get_all_config()})

    def patch(self, request):
        data = request.data or {}
        key = str(data.get("key", "")).strip()
        value = data.get("value")
        if not key or value is None:
            return api_error("Key and value are required.")
        if key == "readiness_weights":
            if not isinstance(value, dict) or abs(sum(float(v) for v in value.values()) - 1.0) > 0.001:
                return api_error("Readiness weights must sum to 1.0.")
        before = SystemConfig.objects.filter(key=key).values_list("value", flat=True).first()
        cfg = set_config(key, value, user=request.user)
        log_audit(request.user, "CONFIG_CHANGE", "SystemConfig", cfg.key, f"Updated config '{key}'.", before=before, after=value, ip_address=get_client_ip(request))
        return api_ok({"key": cfg.key, "value": cfg.value}, "Configuration saved.")


class AuditLogsManageView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        qs = AuditLog.objects.select_related("actor").order_by("-timestamp")
        action = (request.query_params.get("action") or "").strip()
        if action:
            qs = qs.filter(action__icontains=action)
        rows = [
            {
                "id": l.id,
                "actor": l.actor.full_name if l.actor else "System",
                "actor_email": l.actor.email if l.actor else "",
                "action": l.action,
                "entity_type": l.entity_type,
                "entity_id": l.entity_id,
                "description": l.description,
                "before": l.before_json,
                "after": l.after_json,
                "ip_address": l.ip_address,
                "timestamp": l.timestamp.isoformat(),
            }
            for l in qs[:200]
        ]
        return api_ok({"results": rows})
