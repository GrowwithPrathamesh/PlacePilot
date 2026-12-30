from django.urls import path

from . import views

# Declare fixed paths BEFORE parameter paths (<uuid:pk>/) per
urlpatterns = [
    path("", views.RoadmapListView.as_view(), name="roadmap-list"),
    path("generate/", views.RoadmapGenerateView.as_view(), name="roadmap-generate"),
    path("regenerate/", views.RoadmapRegenerateView.as_view(), name="roadmap-regenerate"),
    path("progress/", views.RoadmapProgressView.as_view(), name="roadmap-progress"),
    path("tasks/<int:pk>/", views.RoadmapTaskUpdateView.as_view(), name="roadmap-task-update"),
    path("<uuid:pk>/", views.RoadmapDetailView.as_view(), name="roadmap-detail"),
]
