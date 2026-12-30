from django.urls import path

from . import views

urlpatterns = [
    path("csrf/", views.csrf_view, name="auth-csrf"),
    path("departments/", views.public_departments_view, name="auth-departments"),
    path("register/", views.register_view, name="auth-register"),
    path("login/", views.login_view, name="auth-login"),
    path("logout/", views.logout_view, name="auth-logout"),
    path("me/", views.me_view, name="auth-me"),
    path("forgot-password/", views.forgot_password_view, name="auth-forgot-password"),
    path("reset-password/", views.reset_password_view, name="auth-reset-password"),
    path("change-password/", views.change_password_view, name="auth-change-password"),
]
