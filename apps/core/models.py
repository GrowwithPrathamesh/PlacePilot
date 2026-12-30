from django.db import models


class SystemConfig(models.Model):
    key = models.CharField(max_length=80, primary_key=True)
    value = models.JSONField(default=dict)
    description = models.TextField(blank=True, default="")
    updated_by = models.CharField(max_length=64, blank=True, null=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "system_config"

    def __str__(self):
        return self.key


class AIRequestLog(models.Model):
    STATUS_CHOICES = [
        ("OK", "OK"),
        ("CACHE_HIT", "Cache Hit"),
        ("FALLBACK", "Fallback"),
        ("ERROR", "Error"),
    ]
    user_id = models.CharField(max_length=64, blank=True, null=True, db_index=True)
    task = models.CharField(max_length=60, db_index=True)
    provider = models.CharField(max_length=32)
    model = models.CharField(max_length=80)
    request_id = models.CharField(max_length=32)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    latency_ms = models.IntegerField(default=0)
    tokens_in = models.IntegerField(null=True, blank=True)
    tokens_out = models.IntegerField(null=True, blank=True)
    error_code = models.CharField(max_length=80, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "ai_request_log"
        ordering = ["-created_at"]


class AICache(models.Model):
    cache_key = models.CharField(max_length=64, primary_key=True)
    task = models.CharField(max_length=60, db_index=True)
    response_json = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "ai_cache"


class AIFeedbackReport(models.Model):
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="ai_feedback_reports")
    entity_type = models.CharField(max_length=60)
    entity_id = models.CharField(max_length=64)
    reason = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "ai_feedback_reports"
        ordering = ["-created_at"]
