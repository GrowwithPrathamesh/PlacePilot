import uuid
from django.db import models


class Company(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=160, unique=True)
    description = models.TextField(blank=True, default="")
    website = models.URLField(max_length=240, blank=True, default="")
    industry = models.CharField(max_length=80, default="Technology")
    preparation_topics = models.JSONField(default=list)
    is_demo = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "companies"
        ordering = ["name"]

    def __str__(self):
        return self.name


class CompanyJobRole(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="job_roles")
    job_role = models.ForeignKey("skills.JobRole", on_delete=models.PROTECT)
    job_title = models.CharField(max_length=140)
    job_description = models.TextField(blank=True, default="")

    class Meta:
        db_table = "company_job_roles"
        constraints = [
            models.UniqueConstraint(fields=["company", "job_role"], name="uniq_company_role"),
        ]
