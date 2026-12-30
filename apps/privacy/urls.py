from django.urls import path

from . import views

urlpatterns = [
    path("permissions/", views.PrivacyPermissionsView.as_view(), name="privacy-permissions"),
    path("data-access-history/", views.DataAccessHistoryView.as_view(), name="privacy-history"),
]
