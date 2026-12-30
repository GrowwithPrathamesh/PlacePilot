from django.db import models


class PrivacyPermission(models.Model):
    TYPE_CHOICES = [
        ("PROFILE", "Profile"),
        ("ACADEMIC", "Academic"),
        ("RESUME", "Resume"),
        ("READINESS", "Readiness"),
        ("ASSESSMENT", "Assessment"),
        ("INTERVIEW", "Interview"),
        ("PROJECT", "Project"),
        ("ROADMAP", "Roadmap"),
    ]
    student = models.ForeignKey("students.StudentProfile", on_delete=models.CASCADE, related_name="privacy_permissions")
    permission_type = models.CharField(max_length=16, choices=TYPE_CHOICES)
    granted = models.BooleanField(default=False)
    granted_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "privacy_permissions"
        constraints = [
            models.UniqueConstraint(fields=["student", "permission_type"], name="uniq_student_perm"),
        ]


class DataAccessLog(models.Model):
    viewer = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="data_access_events")
    viewer_role = models.CharField(max_length=16)
    student = models.ForeignKey("students.StudentProfile", on_delete=models.CASCADE, related_name="access_logs")
    category = models.CharField(max_length=32)
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "data_access_logs"
        ordering = ["-timestamp"]
        indexes = [models.Index(fields=["student", "timestamp"])]
