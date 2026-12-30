from django.urls import path

from . import views

urlpatterns = [
    path("", views.InterviewListView.as_view(), name="interviews-list"),
    path("start/", views.InterviewStartView.as_view(), name="interviews-start"),
    path("<uuid:pk>/", views.InterviewDetailView.as_view(), name="interview-detail"),
    path("<uuid:pk>/answer/", views.InterviewAnswerView.as_view(), name="interview-answer"),
    path("<uuid:pk>/complete/", views.InterviewCompleteView.as_view(), name="interview-complete"),
    path("<uuid:pk>/report/", views.InterviewReportView.as_view(), name="interview-report"),
]
