from django.urls import path

from . import views

urlpatterns = [
    path("dashboard/", views.TPODashboardView.as_view(), name="tpo-dashboard"),
    path("students/", views.TPOStudentsView.as_view(), name="tpo-students"),
    path("students/<uuid:pk>/", views.TPOStudentDetailView.as_view(), name="tpo-student-detail"),
    path("skill-gaps/", views.TPOSkillGapsView.as_view(), name="tpo-skill-gaps"),
    path("analytics/", views.TPOAnalyticsView.as_view(), name="tpo-analytics"),
    path("bottlenecks/", views.TPOBottlenecksView.as_view(), name="tpo-bottlenecks"),
    path("drives/", views.TPODrivesView.as_view(), name="tpo-drives"),
    path("drives/<uuid:pk>/", views.TPODriveDetailView.as_view(), name="tpo-drive-detail"),
    path("drives/<uuid:pk>/publish/", views.TPODrivePublishView.as_view(), name="tpo-drive-publish"),
    path("drives/<uuid:pk>/results/", views.TPODriveResultsView.as_view(), name="tpo-drive-results"),
    path("training-recommendations/", views.TPOTrainingRecommendationsView.as_view(), name="tpo-training-recs"),
    path("training-recommendations/<int:pk>/decision/", views.TPOTrainingDecisionView.as_view(), name="tpo-training-decision"),
]
