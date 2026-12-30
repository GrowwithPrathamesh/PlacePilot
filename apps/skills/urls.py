from django.urls import path

from . import views

urlpatterns = [
    path("job-roles/", views.JobRolesListView.as_view(), name="job-roles-list"),
    path("job-roles/<int:pk>/", views.JobRoleDetailView.as_view(), name="job-role-detail"),
    path("skills/", views.SkillsListView.as_view(), name="skills-list"),
    path("skills/categories/", views.SkillCategoriesView.as_view(), name="skills-categories"),
    path("skills/self-rating/", views.SelfRatingView.as_view(), name="skills-self-rating"),
    path("skills/gap-analysis/", views.SkillGapAnalysisView.as_view(), name="skills-gap-analysis"),
    path("skills/gap-history/", views.SkillGapHistoryView.as_view(), name="skills-gap-history"),
]
