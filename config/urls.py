from django.contrib import admin
from django.urls import include, path, re_path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from config import views as frontend_views

urlpatterns = [
    # Django Admin site
    path("admin/", admin.site.urls),
    # API Documentation
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    # REST API v1 — all modules
    path("api/v1/auth/", include("apps.accounts.auth_urls")),
    path("api/v1/manage/", include("apps.accounts.manage_urls")),
    path("api/v1/students/", include("apps.students.urls")),
    path("api/v1/", include("apps.skills.urls")),
    path("api/v1/roadmaps/", include("apps.roadmap.urls")),
    path("api/v1/assessments/", include("apps.assessments.urls")),
    path("api/v1/companies/", include("apps.companies.urls")),
    path("api/v1/drives/", include("apps.placements.urls")),
    path("api/v1/projects/", include("apps.projects.urls")),
    path("api/v1/interviews/", include("apps.interviews.urls")),
    path("api/v1/readiness/", include("apps.readiness.urls")),
    path("api/v1/privacy/", include("apps.privacy.urls")),
    path("api/v1/tpo/", include("apps.training.tpo_urls")),
    path("api/v1/faculty/", include("apps.training.faculty_urls")),
    path("api/v1/community/", include("apps.community.urls")),
    # css/js served from static/, HTML pages from templates/
    re_path(r"^(?P<folder>css|js|img|assets)/(?P<asset_path>.+)$", frontend_views.serve_asset),
    # Frontend HTML pages (friendly URLs + direct /pages/*.html)
    path("favicon.ico", frontend_views.serve_favicon),
    path("healthz", frontend_views.health),
    path("", frontend_views.serve_root, name="frontend-root"),
    # path("community/", frontend_views.serve_page, {"route_key": "community"}, name="community"),

    re_path(r"^(?P<route_key>login|register|forgot-password|pending)/?$", frontend_views.serve_page),
    re_path(r"^(?P<route_key>community)/?$", frontend_views.serve_page),
    re_path(r"^(?P<route_key>student/[a-z0-9\-]+)/?$", frontend_views.serve_page),
    re_path(r"^(?P<route_key>tpo/[a-z0-9\-]+)/?$", frontend_views.serve_page),
    re_path(r"^(?P<route_key>faculty/[a-z0-9\-]+)/?$", frontend_views.serve_page),
    re_path(r"^(?P<route_key>manage/[a-z0-9\-]+)/?$", frontend_views.serve_page),
]
