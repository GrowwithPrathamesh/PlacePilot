import uuid
from django.db import models


class StudentProfile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField("accounts.User", on_delete=models.CASCADE, related_name="student_profile")
    department = models.ForeignKey("accounts.Department", on_delete=models.PROTECT, related_name="students")
    batch = models.ForeignKey("accounts.AcademicBatch", null=True, blank=True, on_delete=models.SET_NULL, related_name="students")
    enrollment_number = models.CharField(max_length=40, unique=True)
    college_name = models.CharField(max_length=160, default="PRPCEM College of Engineering")
    program = models.CharField(max_length=60, default="B.Tech")
    current_year = models.IntegerField(default=3)
    graduation_year = models.IntegerField()
    tenth_percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    twelfth_percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    diploma_percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    cgpa = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    active_backlogs = models.PositiveIntegerField(null=True, blank=True, default=0)
    total_backlogs = models.PositiveIntegerField(null=True, blank=True, default=0)
    target_role = models.ForeignKey("skills.JobRole", null=True, blank=True, on_delete=models.SET_NULL, related_name="students")
    hours_per_week = models.IntegerField(default=10)
    education_path = models.CharField(max_length=10, blank=True, default="")          # "TWELFTH" or "DIPLOMA"
    semester_sgpa = models.JSONField(default=dict, blank=True)                         # {"1": 8.1, "2": 7.9, ...}
    preferred_companies = models.CharField(max_length=300, blank=True, default="")
    career_interests = models.CharField(max_length=300, blank=True, default="")
    certifications = models.JSONField(default=list, blank=True)                        # ["Java - NPTEL", ...]
    project_list = models.JSONField(default=list, blank=True)                              # [{name, description, tech, link}]
    phone = models.CharField(max_length=24, blank=True, default="")
    location = models.CharField(max_length=120, blank=True, default="")
    github_url = models.URLField(max_length=240, blank=True, default="")
    linkedin_url = models.URLField(max_length=240, blank=True, default="")
    portfolio_url = models.URLField(max_length=240, blank=True, default="")
    profile_completion = models.IntegerField(default=0)
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "student_profiles"
        indexes = [
            models.Index(fields=["department"]),
            models.Index(fields=["batch"]),
        ]

    def __str__(self):
        return f"{self.user.email} ({self.enrollment_number})"


class ResumeDocument(models.Model):
    STATUS_CHOICES = [
        ("UPLOADED", "Uploaded"),
        ("EXTRACTED", "Extracted"),
        ("ANALYSED", "Analysed"),
        ("CONFIRMED", "Confirmed"),
        ("FAILED", "Failed"),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name="resumes")
    stored_filename = models.CharField(max_length=120)
    original_name = models.CharField(max_length=160)
    size_bytes = models.IntegerField()
    extracted_text_length = models.IntegerField(default=0)
    extracted_text = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="UPLOADED")
    failure_reason = models.CharField(max_length=80, blank=True, default="")
    ai_report = models.JSONField(null=True, blank=True)
    is_current = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "resume_documents"
        ordering = ["-created_at"]


class Notification(models.Model):
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=140)
    body = models.TextField()
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "notifications"
        ordering = ["-created_at"]
