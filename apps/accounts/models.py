import uuid
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email address is required.")
        email = self.normalize_email(email).lower()
        extra_fields.setdefault("account_status", "PENDING")
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("role", "ADMIN")
        extra_fields.setdefault("account_status", "ACTIVE")
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("first_name", "System")
        extra_fields.setdefault("last_name", "Admin")
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    ROLE_CHOICES = [
        ("STUDENT", "Student"),
        ("TPO", "TPO"),
        ("FACULTY", "Faculty"),
        ("ADMIN", "Admin"),
    ]
    STATUS_CHOICES = [
        ("PENDING", "Pending Verification"),
        ("ACTIVE", "Active"),
        ("REJECTED", "Rejected"),
        ("SUSPENDED", "Suspended"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True, max_length=120)
    first_name = models.CharField(max_length=60)
    last_name = models.CharField(max_length=60)
    role = models.CharField(max_length=16, choices=ROLE_CHOICES, default="STUDENT", db_index=True)
    account_status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="PENDING", db_index=True)
    rejection_reason = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_demo = models.BooleanField(default=False)
    verified_by = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="verified_users")
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    class Meta:
        db_table = "users"

    def save(self, *args, **kwargs):
        self.email = self.email.lower().strip()
        self.is_active = self.account_status in ("ACTIVE", "PENDING")
        super().save(*args, **kwargs)

    @property
    def full_name(self) -> str:
        name = f"{self.first_name} {self.last_name}".strip()
        return name or self.email

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.role})"


class Department(models.Model):
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=20, unique=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "departments"
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} - {self.name}"


class BranchAlias(models.Model):
    alias = models.CharField(max_length=120, unique=True)
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="aliases")

    class Meta:
        db_table = "branch_aliases"

    def save(self, *args, **kwargs):
        self.alias = self.alias.strip().upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.alias} -> {self.department.code}"


class AcademicBatch(models.Model):
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="batches")
    batch_name = models.CharField(max_length=60)
    admission_year = models.IntegerField()
    graduation_year = models.IntegerField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "academic_batches"
        constraints = [
            models.UniqueConstraint(fields=["department", "graduation_year"], name="uniq_dept_grad_year")
        ]
        ordering = ["-graduation_year", "batch_name"]

    def __str__(self):
        return self.batch_name


class FacultyProfile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="faculty_profile")
    employee_id = models.CharField(max_length=40, unique=True)
    designation = models.CharField(max_length=100, default="Assistant Professor")
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "faculty_profiles"

    def __str__(self):
        return f"{self.user.email} ({self.employee_id})"


class TPOProfile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="tpo_profile")
    employee_id = models.CharField(max_length=40, unique=True)
    designation = models.CharField(max_length=100, default="Training & Placement Officer")
    # null department = institution-wide scope
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "tpo_profiles"

    def __str__(self):
        return f"{self.user.email} ({self.employee_id})"


class FacultyBatchAssignment(models.Model):
    faculty = models.ForeignKey(FacultyProfile, on_delete=models.CASCADE, related_name="batch_assignments")
    batch = models.ForeignKey(AcademicBatch, on_delete=models.CASCADE, related_name="faculty_assignments")
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "faculty_batch_assignments"
        constraints = [
            models.UniqueConstraint(fields=["faculty", "batch"], name="uniq_faculty_batch")
        ]


class LoginAttempt(models.Model):
    email = models.CharField(max_length=120, db_index=True)
    ip_address = models.CharField(max_length=64, db_index=True)
    succeeded = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "login_attempts"


class PasswordResetToken(models.Model):
    token_hash = models.CharField(max_length=64, primary_key=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reset_tokens")
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "password_resets"


class AuditLog(models.Model):
    """Append-only security & administrative audit log (BR-16)."""
    actor = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="audit_events")
    action = models.CharField(max_length=60, db_index=True)
    entity_type = models.CharField(max_length=60)
    entity_id = models.CharField(max_length=64)
    description = models.TextField()
    before_json = models.JSONField(null=True, blank=True)
    after_json = models.JSONField(null=True, blank=True)
    ip_address = models.CharField(max_length=64, blank=True, null=True)
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "audit_logs"
        ordering = ["-timestamp"]
