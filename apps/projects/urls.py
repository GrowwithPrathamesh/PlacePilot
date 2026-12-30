from django.urls import path

from . import views

urlpatterns = [
    path("", views.ProjectListView.as_view(), name="projects-list"),
    path("submit/", views.ProjectSubmitView.as_view(), name="projects-submit"),
    path("questions/<int:pk>/answer/", views.ProjectQuestionAnswerView.as_view(), name="project-question-answer"),
    path("<uuid:pk>/", views.ProjectDetailView.as_view(), name="project-detail"),
    path("<uuid:pk>/analyze/", views.ProjectAnalyzeView.as_view(), name="project-analyze"),
    path("<uuid:pk>/evaluate/", views.ProjectEvaluateView.as_view(), name="project-evaluate"),
    path("<uuid:pk>/evaluation/", views.ProjectEvaluationReportView.as_view(), name="project-evaluation"),
]
