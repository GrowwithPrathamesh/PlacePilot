import uuid
from django.db import models


class PlacementDrive(models.Model):
    STATUS_CHOICES = [
        ("DRAFT", "Draft"),
        ("PUBLISHED", "Published"),
        ("REGISTRATION_OPEN", "Registration Open"),
        ("REGISTRATION_CLOSED", "Registration Closed"),
        ("IN_PROGRESS", "In Progress"),
        ("COMPLETED", "Completed"),
        ("CANCELLED", "Cancelled"),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey("companies.Company", on_delete=models.PROTECT, related_name="drives")
    job_role = models.ForeignKey("skills.JobRole", on_delete=models.PROTECT, related_name="drives")
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True, default="")
    package_lpa = models.CharField(max_length=40, blank=True, default="")
    drive_date = models.DateTimeField()
    application_deadline = models.DateTimeField()
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="DRAFT", db_index=True)
    eligible_departments = models.JSONField(default=list)
    criteria_version = models.IntegerField(default=1)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL)
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "placement_drives"
        ordering = ["-drive_date"]

    def __str__(self):
        return self.title


class EligibilityCriterion(models.Model):
    TYPE_CHOICES = [
        ("CGPA", "CGPA"),
        ("TENTH", "10th %"),
        ("TWELFTH", "12th %"),
        ("DIPLOMA", "Diploma %"),
        ("ACTIVE_BACKLOGS", "Active Backlogs"),
        ("TOTAL_BACKLOGS", "Total Backlogs"),
        ("BRANCH", "Branch"),
        ("GRAD_YEAR", "Graduation Year"),
    ]
    OP_CHOICES = [("GTE", ">="), ("LTE", "<="), ("EQ", "=="), ("IN", "IN")]

    drive = models.ForeignKey(PlacementDrive, on_delete=models.CASCADE, related_name="criteria")
    criterion_type = models.CharField(max_length=24, choices=TYPE_CHOICES)
    operator = models.CharField(max_length=6, choices=OP_CHOICES)
    value = models.JSONField()
    is_mandatory = models.BooleanField(default=True)
    group_name = models.CharField(max_length=60, blank=True, default="")
    description = models.CharField(max_length=240, blank=True, default="")

    class Meta:
        db_table = "eligibility_criteria"


class DriveApplication(models.Model):
    STATUS_CHOICES = [("APPLIED", "Applied"), ("WITHDRAWN", "Withdrawn")]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    drive = models.ForeignKey(PlacementDrive, on_delete=models.CASCADE, related_name="applications")
    student = models.ForeignKey("students.StudentProfile", on_delete=models.CASCADE, related_name="drive_applications")
    application_status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="APPLIED")
    applied_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "drive_applications"
        constraints = [
            models.UniqueConstraint(fields=["drive", "student"], name="uniq_drive_student"),
        ]


class EligibilityResult(models.Model):
    """Append-only eligibility check history (BR-15)."""
    OVERALL_CHOICES = [
        ("ELIGIBLE", "Eligible"),
        ("NOT_ELIGIBLE", "Not Eligible"),
        ("CONDITIONALLY_ELIGIBLE", "Conditionally Eligible"),
        ("INSUFFICIENT_INFORMATION", "Insufficient Information"),
    ]
    student = models.ForeignKey("students.StudentProfile", on_delete=models.CASCADE, related_name="eligibility_results")
    drive = models.ForeignKey(PlacementDrive, on_delete=models.CASCADE, related_name="eligibility_results")
    overall = models.CharField(max_length=32, choices=OVERALL_CHOICES)
    details = models.JSONField(default=list)
    criteria_version = models.IntegerField(default=1)
    checked_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "eligibility_results"
        ordering = ["-checked_at"]
        indexes = [models.Index(fields=["student", "drive"])]


class DriveStage(models.Model):
    drive = models.ForeignKey(PlacementDrive, on_delete=models.CASCADE, related_name="stages")
    name = models.CharField(max_length=100)
    sequence_number = models.IntegerField()

    class Meta:
        db_table = "drive_stages"
        ordering = ["sequence_number"]
        constraints = [
            models.UniqueConstraint(fields=["drive", "sequence_number"], name="uniq_drive_stage_seq"),
        ]


class DriveStageResult(models.Model):
    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("PASSED", "Passed"),
        ("FAILED", "Failed"),
        ("WITHDRAWN", "Withdrawn"),
        ("NOT_ATTEMPTED", "Not Attempted"),
    ]
    stage = models.ForeignKey(DriveStage, on_delete=models.CASCADE, related_name="results")
    student = models.ForeignKey("students.StudentProfile", on_delete=models.CASCADE, related_name="stage_results")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDING")
    score = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    remarks = models.TextField(blank=True, default="")
    updated_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "drive_stage_results"
        constraints = [
            models.UniqueConstraint(fields=["stage", "student"], name="uniq_stage_student"),
        ]
