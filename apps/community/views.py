from django.db.models import Q
from rest_framework.views import APIView

from apps.accounts.models import TPOProfile
from apps.accounts.permissions import RolePermission
from apps.core.responses import api_ok, api_error
from apps.privacy.models import PrivacyPermission
from apps.students.models import StudentProfile


class IsStudentOrTPO(RolePermission):
    allowed_roles = ("STUDENT", "TPO")


class CommunityMembersView(APIView):
    permission_classes = [IsStudentOrTPO]

    def get(self, request):
        role_filter = request.query_params.get("role", "all").lower()
        search = request.query_params.get("search", "").strip()

        if role_filter not in ("all", "student", "tpo"):
            return api_error("Invalid role filter.")

        members = []

        # Students who have explicitly disabled PROFILE sharing
        # must not appear in the Community directory.
        hidden_student_ids = PrivacyPermission.objects.filter(
            permission_type="PROFILE",
            granted=False,
        ).values_list("student_id", flat=True)

        if role_filter in ("all", "student"):
            students = StudentProfile.objects.filter(
                user__role="STUDENT",
                user__account_status="ACTIVE",
                user__is_active=True,
            ).exclude(
                id__in=hidden_student_ids
            ).select_related(
                "user", "department", "batch", "target_role"
            ).prefetch_related(
                "skills__skill"
            )

            # Follow the existing TPO department scope.
            if request.user.role == "TPO":
                tpo_profile = getattr(request.user, "tpo_profile", None)

                if tpo_profile and tpo_profile.department_id:
                    students = students.filter(
                        department_id=tpo_profile.department_id
                    )

            if search:
                students = students.filter(
                    Q(user__first_name__icontains=search)
                    | Q(user__last_name__icontains=search)
                    | Q(department__name__icontains=search)
                    | Q(department__code__icontains=search)
                    | Q(target_role__title__icontains=search)
                    | Q(career_interests__icontains=search)
                    | Q(skills__skill__name__icontains=search)
                ).distinct()

            for profile in students.order_by(
                "user__first_name", "user__last_name"
            )[:100]:
                members.append({
                    "id": str(profile.user_id),
                    "name": profile.user.full_name,
                    "role": "STUDENT",
                    "department": profile.department.name,
                    "batch": profile.batch.batch_name if profile.batch else "",
                    "target_role": (
                        profile.target_role.title
                        if profile.target_role else ""
                    ),
                    "skills": [
                        item.skill.name for item in profile.skills.all()
                    ],
                    "interests": profile.career_interests,
                    "github_url": profile.github_url,
                    "linkedin_url": profile.linkedin_url,
                    "portfolio_url": profile.portfolio_url,
                })

        if role_filter in ("all", "tpo"):
            tpos = TPOProfile.objects.filter(
                user__role="TPO",
                user__account_status="ACTIVE",
                user__is_active=True,
            ).select_related("user", "department")

            if search:
                tpos = tpos.filter(
                    Q(user__first_name__icontains=search)
                    | Q(user__last_name__icontains=search)
                    | Q(designation__icontains=search)
                    | Q(department__name__icontains=search)
                )

            for profile in tpos.order_by(
                "user__first_name", "user__last_name"
            )[:100]:
                members.append({
                    "id": str(profile.user_id),
                    "name": profile.user.full_name,
                    "role": "TPO",
                    "designation": profile.designation,
                    "department": (
                        profile.department.name
                        if profile.department else "Institution-wide"
                    ),
                })

        members.sort(key=lambda member: member["name"].lower())

        return api_ok({
            "members": members,
            "count": len(members),
        })