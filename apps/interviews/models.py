import uuid
from django.db import models


class InterviewSession(models.Model):
    TYPE_CHOICES = [("TECHNICAL", "Technical"), ("HR", "HR"), ("APTITUDE", "Aptitude")]
    DIFFICULTY_CHOICES = [("EASY", "Easy"), ("MEDIUM", "Medium"), ("HARD", "Hard")]
    MODE_CHOICES = [("TEXT", "Text"), ("VOICE", "Voice")]
    STATUS_CHOICES = [("IN_PROGRESS", "In Progress"), ("COMPLETED", "Completed"), ("INCOMPLETE", "Incomplete")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey("students.StudentProfile", on_delete=models.CASCADE, related_name="interview_sessions")
    interview_type = models.CharField(max_length=16, choices=TYPE_CHOICES)
    job_role = models.ForeignKey("skills.JobRole", null=True, blank=True, on_delete=models.SET_NULL)
    company = models.ForeignKey("companies.Company", null=True, blank=True, on_delete=models.SET_NULL)
    difficulty = models.CharField(max_length=12, choices=DIFFICULTY_CHOICES, default="MEDIUM")
    mode = models.CharField(max_length=8, choices=MODE_CHOICES, default="TEXT")
    planned_questions = models.IntegerField(default=5)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="IN_PROGRESS")
    overall_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    is_demo = models.BooleanField(default=False)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "interview_sessions"
        ordering = ["-started_at"]


class InterviewQuestion(models.Model):
    session = models.ForeignKey(InterviewSession, on_delete=models.CASCADE, related_name="questions")
    text = models.TextField()
    category = models.CharField(max_length=60, default="CORE")
    difficulty = models.CharField(max_length=12, default="MEDIUM")
    sequence_number = models.IntegerField()
    is_follow_up = models.BooleanField(default=False)
    parent_question = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL)
    expected_concepts = models.JSONField(default=list)

    class Meta:
        db_table = "interview_questions"
        ordering = ["id"]


class InterviewResponse(models.Model):
    STATUS_CHOICES = [("PENDING", "Pending"), ("DONE", "Done"), ("FAILED", "Failed")]
    question = models.OneToOneField(InterviewQuestion, on_delete=models.CASCADE, related_name="response")
    answer_text = models.TextField(blank=True, default="")
    duration_seconds = models.IntegerField(default=0)
    is_skipped = models.BooleanField(default=False)
    score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    components = models.JSONField(null=True, blank=True)
    feedback = models.TextField(blank=True, default="")
    strengths = models.JSONField(default=list)
    weaknesses = models.JSONField(default=list)
    suggested_answer = models.TextField(blank=True, default="")
    evaluation_status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="PENDING")
    ai_source = models.CharField(max_length=20, default="ai")
    flagged_incorrect = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "interview_responses"


class InterviewReport(models.Model):
    session = models.OneToOneField(InterviewSession, on_delete=models.CASCADE, related_name="report")
    overall_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    scores = models.JSONField(default=dict)
    strengths = models.JSONField(default=list)
    weaknesses = models.JSONField(default=list)
    recommendations = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "interview_reports"
