
import os
import sys
from pathlib import Path
from getpass import getpass

# Add PlacePilot project root to Python path
BASE_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django
django.setup()

from django.db import transaction
from apps.accounts.models import User, Department, AcademicBatch, TPOProfile
from apps.students.models import StudentProfile


def get_password(email):
    while True:
        password = getpass(f"Enter password for {email}: ")
        confirm = getpass("Confirm password: ")

        if password != confirm:
            print("Passwords do not match. Try again.")
            continue

        if len(password) < 8:
            print("Password must contain at least 8 characters.")
            continue

        return password


def create_user_account(email, first_name, last_name, role):
    user = User.objects.filter(email=email).first()

    if user:
        if user.role != role:
            raise ValueError(
                f"{email} already exists with role {user.role}."
            )

        print(f"Existing account found: {email}")
        return user

    password = get_password(email)

    user = User.objects.create_user(
        email=email,
        password=password,
        first_name=first_name,
        last_name=last_name,
        role=role,
        account_status="ACTIVE",
        is_demo=True,
    )

    print(f"Created {role} account: {email}")
    return user


@transaction.atomic
def create_demo_accounts():

    # Create or reuse the Demo Department
    department, _ = Department.objects.get_or_create(
        code="DEMO",
        defaults={
            "name": "Demo Department",
            "is_active": True,
        },
    )

    # Create or reuse the Demo Academic Batch
    batch, _ = AcademicBatch.objects.get_or_create(
        department=department,
        graduation_year=2027,
        defaults={
            "batch_name": "Demo Batch 2023-2027",
            "admission_year": 2023,
            "is_active": True,
        },
    )

    # Student 1
    student1 = create_user_account(
        "student1.demo@placepilot.test",
        "Demo",
        "Student One",
        "STUDENT",
    )

    StudentProfile.objects.get_or_create(
        user=student1,
        defaults={
            "department": department,
            "batch": batch,
            "enrollment_number": "DEMO-STU-001",
            "current_year": 4,
            "graduation_year": 2027,
            "career_interests": "Software Development, Web Development",
            "is_demo": True,
        },
    )

    # Student 2
    student2 = create_user_account(
        "student2.demo@placepilot.test",
        "Demo",
        "Student Two",
        "STUDENT",
    )

    StudentProfile.objects.get_or_create(
        user=student2,
        defaults={
            "department": department,
            "batch": batch,
            "enrollment_number": "DEMO-STU-002",
            "current_year": 4,
            "graduation_year": 2027,
            "career_interests": "Artificial Intelligence, Data Science",
            "is_demo": True,
        },
    )

    # TPO
    tpo = create_user_account(
        "tpo.demo@placepilot.test",
        "Demo",
        "TPO",
        "TPO",
    )

    TPOProfile.objects.get_or_create(
        user=tpo,
        defaults={
            "employee_id": "DEMO-TPO-001",
            "designation": "Training & Placement Officer",
            "department": department,
        },
    )

    print("\nDemo account setup completed!")
    print("Students: 2")
    print("TPO: 1")
    print("Department: DEMO")


if __name__ == "__main__":
    create_demo_accounts()
