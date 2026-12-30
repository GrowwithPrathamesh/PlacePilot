import uuid
from django.db import models


class Roadmap(models.Model):
    STATUS_CHOICES = [("ACTIVE", "Active"), ("SUPERSEDED", "Superseded")]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey("students.StudentProfile", on_delete=models.CASCADE, related_name="roadmaps")
    job_role = models.ForeignKey("skills.JobRole", on_delete=models.PROTECT)
    version = models.IntegerField(default=1)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="ACTIVE")
    total_tasks = models.IntegerField(default=0)
    completed_tasks = models.IntegerField(default=0)
    progress_percentage = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    estimated_hours = models.DecimalField(max_digits=7, decimal_places=1, default=0)
    ai_source = models.CharField(max_length=20, default="rules")
    generated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "roadmaps"
        ordering = ["-version"]


class RoadmapPhase(models.Model):
    roadmap = models.ForeignKey(Roadmap, on_delete=models.CASCADE, related_name="phases")
    skill = models.ForeignKey("skills.Skill", null=True, blank=True, on_delete=models.SET_NULL)
    title = models.CharField(max_length=160)
    sequence_number = models.IntegerField()
    priority = models.CharField(max_length=12, default="MEDIUM")
    estimated_hours = models.DecimalField(max_digits=6, decimal_places=1, default=0)

    class Meta:
        db_table = "roadmap_phases"
        ordering = ["sequence_number"]


class RoadmapTask(models.Model):
    STATUS_CHOICES = [
        ("NOT_STARTED", "Not Started"),
        ("IN_PROGRESS", "In Progress"),
        ("COMPLETED", "Completed"),
        ("NEEDS_IMPROVEMENT", "Needs Improvement"),
        ("SKIPPED", "Skipped"),
    ]
    PRIORITY_CHOICES = [("HIGH", "High"), ("MEDIUM", "Medium"), ("LOW", "Low")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phase = models.ForeignKey(RoadmapPhase, on_delete=models.CASCADE, related_name="tasks")
    skill = models.ForeignKey("skills.Skill", null=True, blank=True, on_delete=models.SET_NULL)
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True, default="")
    learning_objectives = models.TextField(blank=True, default="")
    resource_url = models.URLField(max_length=300, blank=True, default="")
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default="MEDIUM")
    estimated_hours = models.DecimalField(max_digits=5, decimal_places=1, default=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="NOT_STARTED")
    carried_from = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL)
    is_revision = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "roadmap_tasks"
