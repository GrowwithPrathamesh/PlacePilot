from django.urls import path

from . import views

urlpatterns = [
    path("dashboard/", views.AdminDashboardView.as_view(), name="manage-dashboard"),
    path("pending-users/", views.PendingUsersView.as_view(), name="manage-pending-users"),
    path("users/", views.ManageUsersListView.as_view(), name="manage-users"),
    path("users/<uuid:pk>/verify/", views.verify_user_view, name="manage-user-verify"),
    path("users/<uuid:pk>/reject/", views.reject_user_view, name="manage-user-reject"),
    path("users/<uuid:pk>/batch/", views.change_student_batch_view, name="manage-user-batch"),
    path("users/<uuid:pk>/status/", views.update_user_status_view, name="manage-user-status"),
    path("departments/", views.DepartmentsManageView.as_view(), name="manage-departments"),
    path("batches/", views.BatchesManageView.as_view(), name="manage-batches"),
    path("faculty-assignments/", views.FacultyAssignmentsManageView.as_view(), name="manage-faculty-assignments"),
    path("skills/", views.SkillsManageView.as_view(), name="manage-skills"),
    path("job-roles/", views.JobRolesManageView.as_view(), name="manage-job-roles"),
    path("role-skills/", views.RoleSkillsManageView.as_view(), name="manage-role-skills"),
    path("branch-aliases/", views.BranchAliasesManageView.as_view(), name="manage-branch-aliases"),
    path("config/", views.SystemConfigManageView.as_view(), name="manage-config"),
    path("audit-logs/", views.AuditLogsManageView.as_view(), name="manage-audit-logs"),
]
