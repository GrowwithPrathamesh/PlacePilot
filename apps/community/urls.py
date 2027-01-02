from django.urls import path

from . import views

urlpatterns = [
    path("members/", views.CommunityMembersView.as_view(), name="community-members"),
]