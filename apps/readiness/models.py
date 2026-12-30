from django.db import models


class ReadinessRecord(models.Model):
    """Append-only readiness history (BR-15)."""
    student = models.ForeignKey("students.StudentProfile", on_delete=models.CASCADE, related_name="readiness_records")
    overall_score = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    display_score = models.IntegerField(null=True, blank=True)
    band = models.CharField(max_length=60, null=True, blank=True)
    technical_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    aptitude_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    project_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    interview_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    weights = models.JSONField(default=dict)
    is_complete = models.BooleanField(default=False)
    missing_categories = models.JSONField(default=list)
    sources = models.JSONField(default=dict)
    calculated_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "readiness_records"
        ordering = ["-calculated_at"]
        indexes = [models.Index(fields=["student", "calculated_at"])]
