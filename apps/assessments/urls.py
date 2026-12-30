from django.urls import path

from . import views

# Declare fixed paths BEFORE parameter paths (<uuid:pk>/) per
urlpatterns = [
    path("", views.AssessmentListView.as_view(), name="assessments-list"),
    path("history/", views.AssessmentHistoryView.as_view(), name="assessments-history"),
    path("attempts/<uuid:pk>/save/", views.AttemptSaveView.as_view(), name="attempt-save"),
    path("attempts/<uuid:pk>/submit/", views.AttemptSubmitView.as_view(), name="attempt-submit"),
    path("attempts/<uuid:pk>/result/", views.AttemptResultView.as_view(), name="attempt-result"),
    path("<uuid:pk>/start/", views.AssessmentStartView.as_view(), name="assessment-start"),
    path("<uuid:pk>/", views.AssessmentDetailView.as_view(), name="assessment-detail"),
]
