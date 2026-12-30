import uuid
from django.db import models
from django.db.models import Q


class Skill(models.Model):
    CATEGORY_CHOICES = [
        ("PROGRAMMING", "Programming"),
        ("FRAMEWORK", "Framework"),
        ("DATABASE", "Database"),
        ("CORE_CS", "Core CS"),
        ("APTITUDE", "Aptitude"),
        ("COMMUNICATION", "Communication"),
        ("PROFESSIONAL", "Professional"),
        ("TOOLS", "Tools"),
    ]
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "skills"
        ordering = ["name"]

    def __str__(self):
        return self.name


class JobRole(models.Model):
    title = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=130, unique=True)
    domain = models.CharField(max_length=80, default="Software Engineering")
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "job_roles"
        ordering = ["title"]

    def __str__(self):
        return self.title


class RoleSkill(models.Model):
    job_role = models.ForeignKey(JobRole, on_delete=models.CASCADE, related_name="role_skills")
    skill = models.ForeignKey(Skill, on_delete=models.PROTECT, related_name="role_requirements")
    required_level = models.IntegerField()
    importance = models.IntegerField()
    is_mandatory = models.BooleanField(default=True)

    class Meta:
        db_table = "role_skills"
        constraints = [
            models.UniqueConstraint(fields=["job_role", "skill"], name="uniq_role_skill"),
            models.CheckConstraint(condition=Q(required_level__gte=1, required_level__lte=5), name="chk_req_level_1_5"),
            models.CheckConstraint(condition=Q(importance__gte=1, importance__lte=3), name="chk_importance_1_3"),
        ]


class SkillDependency(models.Model):
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name="prerequisites")
    prerequisite = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name="dependents")

    class Meta:
        db_table = "skill_dependencies"
        constraints = [
            models.UniqueConstraint(fields=["skill", "prerequisite"], name="uniq_skill_prereq"),
        ]


class StudentSkill(models.Model):
    EVIDENCE_CHOICES = [
        ("ASSESSED", "Assessed"),
        ("UNVERIFIED", "Unverified"),
        ("NOT_ASSESSED", "Not Assessed"),
    ]
    student = models.ForeignKey("students.StudentProfile", on_delete=models.CASCADE, related_name="skills")
    skill = models.ForeignKey(Skill, on_delete=models.PROTECT, related_name="student_skills")
    self_reported_level = models.IntegerField(null=True, blank=True)
    assessed_level = models.IntegerField(null=True, blank=True)
    assessed_question_count = models.IntegerField(default=0)
    effective_level = models.IntegerField(null=True, blank=True)
    evidence_status = models.CharField(max_length=16, choices=EVIDENCE_CHOICES, default="NOT_ASSESSED")
    last_assessed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "student_skills"
        constraints = [
            models.UniqueConstraint(fields=["student", "skill"], name="uniq_student_skill"),
        ]


class SkillGapRun(models.Model):
    """Append-only skill gap run history (BR-15)."""
    TRIGGER_CHOICES = [
        ("ROLE_CHANGE", "Role Change"),
        ("ASSESSMENT", "Assessment"),
        ("MANUAL", "Manual"),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey("students.StudentProfile", on_delete=models.CASCADE, related_name="gap_runs")
    job_role = models.ForeignKey(JobRole, on_delete=models.PROTECT)
    trigger = models.CharField(max_length=20, choices=TRIGGER_CHOICES, default="MANUAL")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "skill_gap_runs"
        ordering = ["-created_at"]


class SkillGapRecord(models.Model):
    GAP_CLASS_CHOICES = [
        ("STRONG", "Strong"),
        ("MODERATE", "Moderate"),
        ("HIGH", "High"),
        ("NOT_ASSESSED", "Not Assessed"),
    ]
    PRIORITY_CHOICES = [
        ("HIGH", "High"),
        ("MEDIUM", "Medium"),
        ("LOW", "Low"),
        ("NONE", "None"),
    ]
    run = models.ForeignKey(SkillGapRun, on_delete=models.CASCADE, related_name="records")
    skill = models.ForeignKey(Skill, on_delete=models.PROTECT)
    required_level = models.IntegerField()
    effective_level = models.IntegerField(null=True, blank=True)
    gap = models.IntegerField(null=True, blank=True)
    gap_class = models.CharField(max_length=16, choices=GAP_CLASS_CHOICES)
    priority_score = models.FloatField(null=True, blank=True)
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, null=True, blank=True)

    class Meta:
        db_table = "skill_gap_records"
        constraints = [
            models.UniqueConstraint(fields=["run", "skill"], name="uniq_gap_run_skill"),
        ]
