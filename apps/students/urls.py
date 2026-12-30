from django.urls import path

from . import views

urlpatterns = [
    path("profile/", views.StudentProfileView.as_view(), name="student-profile"),
    path("dashboard/", views.StudentDashboardView.as_view(), name="student-dashboard"),
    path("target-role/", views.select_target_role_view, name="student-target-role"),
    path("resume/upload/", views.ResumeUploadView.as_view(), name="student-resume-upload"),
    path("resume/analyze/", views.resume_analyze_view, name="student-resume-analyze"),
    path("resume/report/", views.resume_report_view, name="student-resume-report"),
    path("resume/confirm/", views.resume_confirm_view, name="student-resume-confirm"),
    path("resume/<uuid:pk>/download/", views.resume_download_view, name="student-resume-download"),
    path("notifications/", views.NotificationsView.as_view(), name="student-notifications"),
    path("ai-feedback-report/", views.ai_feedback_report_view, name="student-ai-feedback-report"),
]
