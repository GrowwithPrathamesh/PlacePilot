from django.urls import path

from . import views

# Fixed route my-applications/ declared BEFORE <uuid:pk>/ per
urlpatterns = [
    path("my-applications/", views.MyApplicationsView.as_view(), name="drives-my-applications"),
    path("", views.DriveListView.as_view(), name="drives-list"),
    path("<uuid:pk>/", views.DriveDetailView.as_view(), name="drive-detail"),
    path("<uuid:pk>/check-eligibility/", views.DriveCheckEligibilityView.as_view(), name="drive-check-eligibility"),
    path("<uuid:pk>/apply/", views.DriveApplyView.as_view(), name="drive-apply"),
]
