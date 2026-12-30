import uuid
from django.db import models


class ProjectSubmission(models.Model):
    STATUS_CHOICES = [
        ("SUBMITTED", "Submitted"),
        ("FETCHED", "Fetched"),
        ("QUESTIONS_READY", "Questions Ready"),
        ("ANSWERED", "Answered"),
        ("EVALUATED", "Evaluated"),
        ("FAILED", "Failed"),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey("students.StudentProfile", on_delete=models.CASCADE, related_name="projects")
    project_name = models.CharField(max_length=120)
    repository_url = models.URLField(max_length=300)
    repo_full_name = models.CharField(max_length=160)
    description = models.TextField(blank=True, default="")
    technology_stack = models.CharField(max_length=240, blank=True, default="")
    student_contribution = models.TextField(blank=True, default="")
    category = models.CharField(max_length=60, default="Web App")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="SUBMITTED")
    failure_reason = models.TextField(blank=True, default="")
    repo_summary = models.JSONField(null=True, blank=True)
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "project_submissions"
        ordering = ["-created_at"]


class ProjectEvaluation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    submission = models.ForeignKey(ProjectSubmission, on_delete=models.CASCADE, related_name="evaluations")
    documentation_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    architecture_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    code_quality_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    technology_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    understanding_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    overall_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    summary = models.TextField(blank=True, default="")
    architecture_notes = models.TextField(blank=True, default="")
    technologies = models.JSONField(default=list)
    feedback = models.TextField(blank=True, default="")
    strengths = models.JSONField(default=list)
    weaknesses = models.JSONField(default=list)
    limitations = models.TextField(
        default="Evaluation is based on selected fetched files only; not a security audit; team contribution is declared by the student."
    )
    ai_source = models.CharField(max_length=20, default="ai")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "project_evaluations"
        ordering = ["-created_at"]


class ProjectQuestion(models.Model):
    evaluation = models.ForeignKey(ProjectEvaluation, on_delete=models.CASCADE, related_name="questions")
    text = models.TextField()
    category = models.CharField(max_length=32)
    difficulty = models.CharField(max_length=12, default="MEDIUM")
    expected_concepts = models.JSONField(default=list)
    source_file = models.CharField(max_length=240)
    sequence_number = models.IntegerField()

    class Meta:
        db_table = "project_questions"
        ordering = ["sequence_number"]


class ProjectAnswer(models.Model):
    question = models.OneToOneField(ProjectQuestion, on_delete=models.CASCADE, related_name="answer")
    student_answer = models.TextField(blank=True, default="")
    score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    feedback = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "project_answers"


class RepoCache(models.Model):
    repo_full_name = models.CharField(max_length=160, primary_key=True)
    etag = models.CharField(max_length=160, blank=True, default="")
    payload = models.JSONField()
    fetched_at = models.DateTimeField()

    class Meta:
        db_table = "repo_cache"
