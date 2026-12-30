from django.urls import path

from . import views

urlpatterns = [
    path("current/", views.ReadinessCurrentView.as_view(), name="readiness-current"),
    path("calculate/", views.ReadinessCalculateView.as_view(), name="readiness-calculate"),
    path("history/", views.ReadinessHistoryView.as_view(), name="readiness-history"),
    path("breakdown/", views.ReadinessBreakdownView.as_view(), name="readiness-breakdown"),
]
