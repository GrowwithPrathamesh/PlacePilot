from django.db import models


class TrainingRecommendation(models.Model):
    PRIORITY_CHOICES = [("HIGH", "High"), ("MEDIUM", "Medium"), ("LOW", "Low")]
    SOURCE_CHOICES = [("SYSTEM", "System"), ("FACULTY", "Faculty")]
    STATUS_CHOICES = [("SUGGESTED", "Suggested"), ("APPROVED", "Approved"), ("REJECTED", "Rejected")]

    skill = models.ForeignKey("skills.Skill", null=True, blank=True, on_delete=models.SET_NULL)
    topic = models.CharField(max_length=160)
    reason = models.TextField()
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default="MEDIUM")
    affected_students = models.IntegerField(default=0)
    assessed_students = models.IntegerField(default=0)
    gap_percentage = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    source = models.CharField(max_length=12, choices=SOURCE_CHOICES, default="SYSTEM")
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="SUGGESTED")
    suggested_activity = models.TextField(blank=True, default="")
    proposed_format = models.CharField(max_length=60, default="Workshop")
    submitted_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="submitted_trainings")
    decided_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="decided_trainings")
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "training_recommendations"
        ordering = ["-created_at"]


class TrainingActivity(models.Model):
    STATUS_CHOICES = [
        ("PLANNED", "Planned"),
        ("IN_PROGRESS", "In Progress"),
        ("COMPLETED", "Completed"),
        ("CANCELLED", "Cancelled"),
    ]
    recommendation = models.ForeignKey(TrainingRecommendation, null=True, blank=True, on_delete=models.SET_NULL, related_name="activities")
    title = models.CharField(max_length=180)
    batch = models.ForeignKey("accounts.AcademicBatch", null=True, blank=True, on_delete=models.SET_NULL)
    scheduled_on = models.DateField()
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="PLANNED")
    baseline_gap_percentage = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    followup_gap_percentage = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    notes = models.TextField(blank=True, default="")
    created_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "training_activities"
        ordering = ["-scheduled_on"]
