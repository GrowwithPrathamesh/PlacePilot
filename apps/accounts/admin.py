from django.contrib import admin

from .models import (
    AcademicBatch,
    AuditLog,
    BranchAlias,
    Department,
    FacultyBatchAssignment,
    FacultyProfile,
    TPOProfile,
    User,
)


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("email", "first_name", "last_name", "role", "account_status", "is_demo", "created_at")
    list_filter = ("role", "account_status", "is_demo")
    search_fields = ("email", "first_name", "last_name")


admin.site.register(Department)
admin.site.register(BranchAlias)
admin.site.register(AcademicBatch)
admin.site.register(FacultyProfile)
admin.site.register(TPOProfile)
admin.site.register(FacultyBatchAssignment)
admin.site.register(AuditLog)
