"""Single-choke-point Privacy Scope Enforcer."""

from django.utils import timezone

from apps.students.models import StudentProfile

from .models import DataAccessLog, PrivacyPermission

PRIVACY_CATEGORIES = [
    "PROFILE",
    "ACADEMIC",
    "RESUME",
    "READINESS",
    "ASSESSMENT",
    "INTERVIEW",
    "PROJECT",
    "ROADMAP",
]


def ensure_default_privacy_rows(student: StudentProfile) -> None:
    """Create default privacy rows: OFF for everything except basic PROFILE."""
    now = timezone.now()
    existing = set(
        PrivacyPermission.objects.filter(student=student).values_list("permission_type", flat=True)
    )
    to_create = []
    for cat in PRIVACY_CATEGORIES:
        if cat not in existing:
            granted = cat == "PROFILE"
            to_create.append(
                PrivacyPermission(
                    student=student,
                    permission_type=cat,
                    granted=granted,
                    granted_at=now if granted else None,
                    revoked_at=None,
                )
            )
    if to_create:
        PrivacyPermission.objects.bulk_create(to_create, ignore_conflicts=True)


def preload_privacy(students: list) -> list:
    """Load every student's sharing switches in one query (avoids one query per student in list views)."""
    ids = [s.id for s in students]
    by_student: dict = {}
    for sid, ptype, granted in PrivacyPermission.objects.filter(student_id__in=ids).values_list(
        "student_id", "permission_type", "granted"
    ):
        by_student.setdefault(sid, {})[ptype] = bool(granted)
    for s in students:
        s._privacy_rows = by_student.get(s.id, {})
    return students


def latest_per_student(queryset, students: list, order_field: str) -> dict:
    """Return {student_id: newest row} using a single query. queryset must have a `student` FK."""
    out: dict = {}
    for row in queryset.filter(student_id__in=[s.id for s in students]).order_by("student_id", f"-{order_field}"):
        out.setdefault(row.student_id, row)
    return out


def get_student_privacy_map(student: StudentProfile) -> dict[str, bool]:
    cached = getattr(student, "_privacy_rows", None)
    if cached is not None:
        result = {cat: (cat == "PROFILE") for cat in PRIVACY_CATEGORIES}
        result.update(cached)
        return result
    ensure_default_privacy_rows(student)
    result = {cat: (cat == "PROFILE") for cat in PRIVACY_CATEGORIES}
    for p_type, granted in PrivacyPermission.objects.filter(student=student).values_list(
        "permission_type", "granted"
    ):
        result[p_type] = bool(granted)
    return result


def has_privacy_grant(student: StudentProfile, category: str) -> bool:
    cached = getattr(student, "_privacy_rows", None)
    if cached is not None:
        return cached[category] if category in cached else category == "PROFILE"
    row = PrivacyPermission.objects.filter(student=student, permission_type=category).first()
    if row is None:
        return category == "PROFILE"
    return bool(row.granted)


def students_in_scope(viewer, department_id=None, batch_id=None, role_id=None):
    """Return ACTIVE StudentProfile queryset strictly scoped to viewer role.

    - FACULTY: only batches assigned via FacultyBatchAssignment.
    - TPO: department-scoped if tpo_profile.department_id is set; institution-wide if null.
    - STUDENT: own profile only.
    - ADMIN: all ACTIVE students.
    """
    qs = StudentProfile.objects.select_related(
        "user", "department", "batch", "target_role"
    ).filter(user__account_status="ACTIVE")

    role = getattr(viewer, "role", None)
    if role == "FACULTY":
        fac = getattr(viewer, "faculty_profile", None)
        if not fac:
            return qs.none()
        batch_ids = fac.batch_assignments.values_list("batch_id", flat=True)
        qs = qs.filter(batch_id__in=batch_ids)
    elif role == "TPO":
        tpo = getattr(viewer, "tpo_profile", None)
        if tpo and tpo.department_id:
            qs = qs.filter(department_id=tpo.department_id)
    elif role == "STUDENT":
        qs = qs.filter(user=viewer)
    elif role != "ADMIN":
        return qs.none()

    if department_id:
        qs = qs.filter(department_id=department_id)
    if batch_id:
        qs = qs.filter(batch_id=batch_id)
    if role_id:
        qs = qs.filter(target_role_id=role_id)

    return qs.order_by("user__first_name", "user__last_name")


def students_visible_to(viewer, category: str):
    """Single helper returning students visible to viewer AND sharing the given privacy category."""
    qs = students_in_scope(viewer)
    if getattr(viewer, "role", None) == "STUDENT":
        return qs
    if category == "PROFILE":
        # Default ON unless explicitly revoked
        revoked_ids = PrivacyPermission.objects.filter(
            permission_type="PROFILE", granted=False
        ).values_list("student_id", flat=True)
        return qs.exclude(id__in=revoked_ids)
    shared_ids = PrivacyPermission.objects.filter(
        permission_type=category, granted=True
    ).values_list("student_id", flat=True)
    return qs.filter(id__in=shared_ids)


def can_viewer_access_student(viewer, student: StudentProfile) -> bool:
    role = getattr(viewer, "role", None)
    if role == "ADMIN":
        return True
    if role == "STUDENT":
        return student.user_id == viewer.id
    return students_in_scope(viewer).filter(id=student.id).exists()


def log_access(viewer, student: StudentProfile, category: str) -> None:
    """Record DataAccessLog entry when TPO/Faculty/Admin views a student's data."""
    if getattr(viewer, "role", None) == "STUDENT":
        return
    try:
        DataAccessLog.objects.create(
            viewer=viewer,
            viewer_role=getattr(viewer, "role", "") or "",
            student=student,
            category=category,
        )
    except Exception:
        pass
