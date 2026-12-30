from django.urls import path

from . import views

urlpatterns = [
    path("", views.CompanyListView.as_view(), name="companies-list"),
    path("<int:pk>/", views.CompanyDetailView.as_view(), name="company-detail"),
    path("<int:pk>/drives/", views.CompanyDrivesView.as_view(), name="company-drives"),
]
