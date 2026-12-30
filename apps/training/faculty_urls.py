from django.urls import path

from . import views

urlpatterns = [
    path("dashboard/", views.FacultyDashboardView.as_view(), name="faculty-dashboard"),
    path("batches/", views.FacultyBatchesView.as_view(), name="faculty-batches"),
    path("students/", views.FacultyStudentsView.as_view(), name="faculty-students"),
    path("progress/", views.FacultyProgressView.as_view(), name="faculty-progress"),
    path("skill-gaps/", views.FacultySkillGapsView.as_view(), name="faculty-skill-gaps"),
    path("training-suggestions/", views.FacultyTrainingSuggestionsView.as_view(), name="faculty-training-suggestions"),
]
