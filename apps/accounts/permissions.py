from rest_framework.permissions import BasePermission
from rest_framework.throttling import UserRateThrottle


class RolePermission(BasePermission):
    allowed_roles = ()

    def has_permission(self, request, view):
        u = request.user
        return bool(
            u
            and u.is_authenticated
            and u.account_status == "ACTIVE"
            and u.role in self.allowed_roles
        )


class IsActiveUser(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.account_status == "ACTIVE")


class IsStudent(RolePermission):
    allowed_roles = ("STUDENT",)


class IsTPO(RolePermission):
    allowed_roles = ("TPO",)


class IsFaculty(RolePermission):
    allowed_roles = ("FACULTY",)


class IsAdminRole(RolePermission):
    allowed_roles = ("ADMIN",)


class IsTPOOrFaculty(RolePermission):
    allowed_roles = ("TPO", "FACULTY")


class AIRateThrottle(UserRateThrottle):
    scope = "ai"

