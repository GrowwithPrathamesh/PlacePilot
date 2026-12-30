"""Idempotent demo seed command: python manage.py seed_demo."""

from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from apps.accounts.models import (
    AcademicBatch,
    AuditLog,
    BranchAlias,
    Department,
    FacultyBatchAssignment,
    FacultyProfile,
    TPOProfile,
    User,
)
from apps.assessments.models import (
    Assessment,
    AssessmentAttempt,
    Question,
    QuestionOption,
    QuestionSkill,
)
from apps.companies.models import Company, CompanyJobRole
from apps.core.config_service import DEFAULT_CONFIG
from apps.core.models import SystemConfig
from apps.interviews.models import InterviewReport, InterviewSession
from apps.placements.models import (
    DriveApplication,
    DriveStage,
    DriveStageResult,
    EligibilityCriterion,
    PlacementDrive,
)
from apps.privacy.models import PrivacyPermission
from apps.privacy.scope import ensure_default_privacy_rows
from apps.projects.models import ProjectEvaluation, ProjectSubmission
from apps.readiness.services import recalculate_and_save_readiness
from apps.roadmap.services import generate_roadmap, recompute_roadmap_counts
from apps.skills.models import JobRole, RoleSkill, Skill, SkillDependency, StudentSkill
from apps.skills.services import run_skill_gap_analysis
from apps.students.models import Notification, StudentProfile
from apps.training.models import TrainingRecommendation

from .question_bank import QUESTION_BANK

SKILLS_SEED = [
    ("Java", "PROGRAMMING", "Core Java, Collections, Streams, JVM internals"),
    ("Python", "PROGRAMMING", "Core Python, data structures, scripting"),
    ("JavaScript", "PROGRAMMING", "ES6+, async/await, closures, DOM"),
    ("TypeScript", "PROGRAMMING", "Static typing, generics, interfaces"),
    ("C++", "PROGRAMMING", "STL, pointers, memory management"),
    ("OOP", "CORE_CS", "Encapsulation, inheritance, polymorphism, SOLID"),
    ("Collections", "PROGRAMMING", "List, Set, Map, hashing, iterators"),
    ("DSA", "CORE_CS", "Arrays, trees, graphs, DP, sorting, complexity"),
    ("SQL and DBMS", "DATABASE", "Joins, indexing, normalization, ACID"),
    ("SQL", "DATABASE", "Analytical queries, window functions, CTEs"),
    ("Spring Boot", "FRAMEWORK", "Spring IoC, JPA, REST services"),
    ("Django or Flask", "FRAMEWORK", "Python backend web frameworks"),
    ("REST API", "CORE_CS", "HTTP semantics, status codes, auth, versioning"),
    ("HTML CSS JS", "FRAMEWORK", "Semantic HTML, responsive CSS, browser APIs"),
    ("A backend framework", "FRAMEWORK", "Django, Spring Boot, or Flask server APIs"),
    ("Git", "TOOLS", "Branching, merging, PR workflows"),
    ("Operating Systems", "CORE_CS", "Processes, threads, scheduling, deadlocks"),
    ("Computer Networks", "CORE_CS", "TCP/IP, HTTP, DNS, TLS basics"),
    ("Aptitude", "APTITUDE", "Quantitative, logical, and verbal reasoning"),
    ("Communication", "COMMUNICATION", "Structured speaking, active listening, clarity"),
    ("Excel", "TOOLS", "Pivot tables, lookups, formulas, cleaning"),
    ("Python (pandas)", "PROGRAMMING", "DataFrames, groupby, cleaning, merges"),
    ("Statistics", "APTITUDE", "Probability, distributions, hypothesis testing"),
    ("Data visualisation", "TOOLS", "Chart selection, storytelling, dashboards"),
    ("System Design", "CORE_CS", "Scalability, caching, load balancing basics"),
    ("Docker", "TOOLS", "Containerization and image builds"),
    ("Testing", "PROFESSIONAL", "Unit testing, integration tests, edge cases"),
    ("Security Basics", "PROFESSIONAL", "Auth, OWASP top 10, input validation"),
]

ROLES_SEED = [
    ("Java Backend Developer", "Backend Engineering", "Design scalable backend APIs, relational data models, and services in Java and Spring Boot.", [
        ("Java", 5, 3, True), ("OOP", 4, 3, True), ("Collections", 4, 2, True), ("SQL and DBMS", 4, 2, True),
        ("Spring Boot", 4, 3, True), ("REST API", 4, 3, True), ("DSA", 5, 3, True), ("Git", 3, 1, False),
        ("Aptitude", 3, 2, True), ("Communication", 3, 2, False),
    ]),
    ("Python Developer", "Backend Engineering", "Build APIs, automation pipelines, and data-backed services using Python, Django/Flask, and SQL.", [
        ("Python", 5, 3, True), ("OOP", 4, 2, True), ("Django or Flask", 4, 3, True),
        ("SQL", 4, 2, True), ("DSA", 4, 3, True), ("Git", 3, 1, False),
    ]),
    ("Data Analyst", "Data & Analytics", "Transform raw business data into insights with SQL, Excel, Python (pandas), and statistics.", [
        ("SQL", 5, 3, True), ("Excel", 4, 2, True), ("Python (pandas)", 4, 3, True),
        ("Statistics", 4, 3, True), ("Data visualisation", 3, 2, False),
    ]),
    ("Full Stack Developer", "Web Engineering", "Ship end-to-end web products spanning responsive UIs, REST APIs, relational databases, and algorithms.", [
        ("HTML CSS JS", 4, 3, True), ("A backend framework", 4, 3, True), ("SQL", 4, 2, True),
        ("REST API", 4, 3, True), ("DSA", 4, 2, True),
    ]),
    ("Software Engineer", "Product Engineering", "Generalist software engineering role emphasizing DSA, OOP, DBMS, REST APIs, and problem solving.", [
        ("DSA", 5, 3, True), ("OOP", 4, 3, True), ("SQL and DBMS", 4, 2, True), ("Java", 4, 2, False),
        ("REST API", 4, 2, True), ("Aptitude", 3, 2, True), ("Git", 3, 1, False),
    ]),
]

DEPENDENCIES_SEED = [
    ("Spring Boot", "Java"),
    ("Collections", "Java"),
    ("REST API", "SQL and DBMS"),
    ("Django or Flask", "Python"),
    ("Python (pandas)", "Python"),
    ("Java", "OOP"),
    ("Spring Boot", "OOP"),
]

STUDENT_NAMES = [
    ("Riya", "Deshmukh"), ("Aarav", "Kulkarni"), ("Sneha", "Patil"), ("Rohan", "Joshi"),
    ("Priya", "Sharma"), ("Kunal", "Verma"), ("Neha", "Desai"), ("Aditya", "Nair"),
    ("Pooja", "Iyer"), ("Siddharth", "Rao"), ("Tanvi", "Gokhale"), ("Omkar", "Shinde"),
    ("Ananya", "Mehta"), ("Harsh", "Gupta"), ("Kavya", "Reddy"), ("Pranav", "Bhosale"),
    ("Divya", "Menon"), ("Nikhil", "Tiwari"), ("Isha", "Agarwal"), ("Varun", "Chopra"),
    ("Sakshi", "More"), ("Yash", "Malhotra"), ("Meera", "Jain"), ("Arjun", "Bansal"),
    ("Aditi", "Kadam"), ("Shubham", "Chavan"), ("Ritika", "Kapoor"), ("Akash", "Yadav"),
    ("Shruti", "Pawaskar"), ("Devansh", "Soni"), ("Nandini", "Pillai"), ("Tejas", "Gawande"),
    ("Bhavna", "Rathod"), ("Gaurav", "Mishra"), ("Komal", "Sawant"), ("Manish", "Pandey"),
    ("Rashi", "Khandelwal"), ("Samarth", "Jadhav"), ("Pallavi", "Kale"), ("Vivek", "Sutar"),
]


class Command(BaseCommand):
    help = "Idempotently seed PlacePilot demo database with 40 CSE 2027 students, question bank, and Sample Tech Co (Demo) drive."

    def _create_admin(self):
        email = (getattr(settings, "ADMIN_EMAIL", "") or "admin@placepilot.edu").strip().lower()
        password = getattr(settings, "ADMIN_PASSWORD", "") or ""
        if User.objects.filter(role="ADMIN").exists():
            self.stdout.write("Admin account already exists - not changed.")
            return
        if not password:
            self.stdout.write(self.style.WARNING("ADMIN_PASSWORD is empty in .env - admin account NOT created."))
            return
        user = User.objects.create_user(
            email=email, password=password, first_name="System", last_name="Administrator",
            role="ADMIN", account_status="ACTIVE", is_staff=True,
        )
        user.is_superuser = True
        user.save(update_fields=["is_superuser"])
        self.stdout.write(self.style.SUCCESS(f"Admin account created: {email}"))

    @transaction.atomic
    def handle(self, *args, **options):
        master_only = getattr(self, "master_only", False)
        demo_pw = getattr(settings, "DEMO_ACCOUNT_PASSWORD", "") or "PlacePilot@2026"

        # 0. Default SystemConfig
        for key, val in DEFAULT_CONFIG.items():
            SystemConfig.objects.get_or_create(key=key, defaults={"value": val})

        # 1. Departments & Branch Aliases
        cse, _ = Department.objects.get_or_create(code="CSE", defaults={"name": "Computer Science and Engineering"})
        it, _ = Department.objects.get_or_create(code="IT", defaults={"name": "Information Technology"})
        ece, _ = Department.objects.get_or_create(code="ECE", defaults={"name": "Electronics and Communication Engineering"})

        aliases = [
            ("COMPUTER ENGINEERING", cse), ("COMPUTER SCIENCE", cse),
            ("COMPUTER SCIENCE AND ENGINEERING", cse), ("CSE", cse),
            ("INFORMATION TECHNOLOGY", it), ("IT", it),
            ("ELECTRONICS AND COMMUNICATION", ece), ("ELECTRONICS AND TELECOMMUNICATION", ece),
            ("ENTC", ece), ("ECE", ece),
        ]
        for alias, dept in aliases:
            BranchAlias.objects.get_or_create(alias=alias, defaults={"department": dept})

        # 2. Batches
        cse_batch, _ = AcademicBatch.objects.get_or_create(department=cse, graduation_year=2027, defaults={"batch_name": "CSE 2027", "admission_year": 2023})
        AcademicBatch.objects.get_or_create(department=it, graduation_year=2027, defaults={"batch_name": "IT 2027", "admission_year": 2023})
        AcademicBatch.objects.get_or_create(department=ece, graduation_year=2027, defaults={"batch_name": "ECE 2027", "admission_year": 2023})

        # 3. Skills
        skill_map = {}
        for name, cat, desc in SKILLS_SEED:
            sk, _ = Skill.objects.get_or_create(slug=slugify(name), defaults={"name": name, "category": cat, "description": desc})
            skill_map[name] = sk

        # 4. Job Roles & Role Skills
        role_map = {}
        for title, domain, desc, rskills in ROLES_SEED:
            role, _ = JobRole.objects.get_or_create(slug=slugify(title), defaults={"title": title, "domain": domain, "description": desc})
            role_map[title] = role
            for sname, req, imp, mand in rskills:
                if sname in skill_map:
                    RoleSkill.objects.get_or_create(
                        job_role=role,
                        skill=skill_map[sname],
                        defaults={"required_level": req, "importance": imp, "is_mandatory": mand},
                    )

        # 5. Skill Dependencies
        for sname, pname in DEPENDENCIES_SEED:
            if sname in skill_map and pname in skill_map:
                SkillDependency.objects.get_or_create(skill=skill_map[sname], prerequisite=skill_map[pname])

        if not master_only:
            # 6. Staff accounts
            def ensure_user(email, first, last, role, acct_status="ACTIVE", is_staff=False, verified_by=None):
                user = User.objects.filter(email=email).first()
                if not user:
                    user = User.objects.create_user(
                        email=email, password=demo_pw, first_name=first, last_name=last,
                        role=role, account_status=acct_status, is_staff=is_staff, is_demo=True,
                    )
                    if verified_by:
                        user.verified_by = verified_by
                        user.verified_at = timezone.now()
                        user.save(update_fields=["verified_by", "verified_at"])
                return user

            admin = ensure_user("admin@placepilot.edu", "System", "Administrator", "ADMIN", is_staff=True)
            tpo = ensure_user("tpo@placepilot.edu", "Rajesh", "Patil", "TPO", verified_by=admin)
            faculty = ensure_user("faculty@placepilot.edu", "Sunil", "Joshi", "FACULTY", verified_by=admin)
            pending_user = ensure_user("pending.student@college.edu", "Amit", "Suryawanshi", "STUDENT", acct_status="PENDING")

            TPOProfile.objects.get_or_create(user=tpo, defaults={"employee_id": "EMP-TPO-01", "designation": "Head of Training & Placement", "department": None})
            fac_profile, _ = FacultyProfile.objects.get_or_create(user=faculty, defaults={"employee_id": "EMP-FAC-01", "designation": "Associate Professor (DBMS Mentor)", "department": cse})
            FacultyBatchAssignment.objects.get_or_create(faculty=fac_profile, batch=cse_batch)

            pend_sp, _ = StudentProfile.objects.get_or_create(
                user=pending_user,
                defaults={"department": cse, "batch": cse_batch, "enrollment_number": "CSE27-PEND-01", "current_year": 3, "graduation_year": 2027, "profile_completion": 15, "is_demo": True},
            )
            ensure_default_privacy_rows(pend_sp)

            # 7. Demo Company & Placement Drive
            se_role = role_map["Software Engineer"]
            java_role = role_map["Java Backend Developer"]
            company, _ = Company.objects.get_or_create(
                name="Sample Tech Co (Demo)",
                defaults={
                    "description": "Product-focused software engineering firm hiring fresh graduates. Sample demo company record.",
                    "website": "https://example.com",
                    "industry": "Software & Cloud Services",
                    "preparation_topics": ["Arrays and strings", "Sorting and searching", "OOP", "SQL basics", "Quantitative aptitude", "Logical reasoning"],
                    "is_demo": True,
                },
            )
            CompanyJobRole.objects.get_or_create(company=company, job_role=se_role, defaults={"job_title": "Software Engineer (Graduate Trainee)", "job_description": "Build scalable web APIs and clean modular services."})

            drive, drive_created = PlacementDrive.objects.get_or_create(
                company=company,
                job_role=se_role,
                title="Sample Tech Co — Software Engineer Drive (Demo)",
                defaults={
                    "description": "Campus placement drive for 2027 batch across CSE, IT, and ECE. Final eligibility is subject to official verification.",
                    "drive_date": timezone.now() + timedelta(days=28),
                    "application_deadline": timezone.now() + timedelta(days=18),
                    "status": "REGISTRATION_OPEN",
                    "criteria_version": 1,
                    "created_by": tpo,
                    "is_demo": True,
                },
            )
            drive.eligible_departments = ["CSE", "IT", "ECE"]
            drive.save(update_fields=["eligible_departments"])
            if drive_created:
                criteria = [
                    ("CGPA", "GTE", 7.0, True, "", "CGPA 7.0 or higher"),
                    ("TENTH", "GTE", 60, True, "", "10th percentage 60% or higher"),
                    ("TWELFTH", "GTE", 60, True, "12TH_OR_DIPLOMA", "12th percentage 60% or higher"),
                    ("DIPLOMA", "GTE", 60, True, "12TH_OR_DIPLOMA", "Diploma percentage 60% or higher"),
                    ("ACTIVE_BACKLOGS", "LTE", 0, True, "", "0 active backlogs"),
                    ("BRANCH", "IN", ["CSE", "IT", "ECE"], True, "", "Branch in CSE, IT, or ECE (aliases applied)"),
                    ("GRAD_YEAR", "EQ", 2027, True, "", "Graduation year 2027"),
                    ("TOTAL_BACKLOGS", "LTE", 2, False, "", "Total backlogs 2 or fewer (advisory)"),
                ]
                for ctype, op, val, mand, grp, desc in criteria:
                    EligibilityCriterion.objects.create(drive=drive, criterion_type=ctype, operator=op, value=val, is_mandatory=mand, group_name=grp, description=desc)

            stage_names = ["Aptitude test", "Technical assessment", "Technical interview", "HR interview"]
            stages = []
            for idx, name in enumerate(stage_names, start=1):
                st, _ = DriveStage.objects.get_or_create(drive=drive, sequence_number=idx, defaults={"name": name})
                stages.append(st)

        else:
            se_role = role_map["Software Engineer"]
            java_role = role_map["Java Backend Developer"]
            company = None

        # 8. Assessments from question bank
        specs = [
            ("DSA Core Problem-Solving Set", "TECHNICAL", "DSA", java_role, None, "MEDIUM", 20, lambda q: q["topic"] == "DSA"),
            ("OOP & Design Principles Assessment", "TECHNICAL", "OOP", java_role, None, "MEDIUM", 15, lambda q: q["topic"] == "OOP"),
            ("DBMS & SQL Foundations", "TECHNICAL", "DBMS", java_role, None, "MEDIUM", 15, lambda q: q["topic"] == "DBMS"),
            ("Java & Spring Boot Essentials", "TECHNICAL", "Java", java_role, None, "MEDIUM", 15, lambda q: q["topic"] == "Java"),
            ("Quantitative & Logical Aptitude Set", "APTITUDE", "Quantitative Aptitude", None, None, "MEDIUM", 18, lambda q: q["topic"] == "Aptitude"),
            ("Java Backend Developer Skill Quiz", "SKILL_QUIZ", "Role Diagnostic", java_role, None, "MEDIUM", 25, lambda q: q["topic"] in ("DSA", "OOP", "DBMS", "Java")),
            ("Sample Tech Co — DSA Practice Set (Demo)", "COMPANY", "Company DSA", se_role, company, "MEDIUM", 20, lambda q: q["topic"] in ("DSA", "OOP")),
            ("Sample Tech Co — Aptitude Practice Set (Demo)", "COMPANY", "Company Aptitude", se_role, company, "EASY", 15, lambda q: q["topic"] == "Aptitude"),
        ]
        assessment_by_topic = {}
        for title, cat, topic, role, comp, diff, dur, pred in specs:
            if master_only and cat == "COMPANY":
                continue
            qs = [q for q in QUESTION_BANK if pred(q)]
            ass, created = Assessment.objects.get_or_create(
                title=title,
                defaults={
                    "description": "Practice set based on the typical pattern - not official company questions." if comp else f"Curated {topic} assessment set.",
                    "category": cat, "topic": topic, "job_role": role, "company": comp,
                    "difficulty": diff, "duration_minutes": dur, "total_marks": len(qs),
                    "is_published": True, "is_demo": not master_only,
                },
            )
            if created:
                for q in qs:
                    q_obj = Question.objects.create(
                        assessment=ass, question_text=q["text"], question_type="MCQ_SINGLE",
                        topic=q["topic"], difficulty=q["difficulty"], marks=Decimal("1"), explanation=q["explanation"],
                    )
                    for opt_text, is_corr in q["options"]:
                        QuestionOption.objects.create(question=q_obj, option_text=opt_text, is_correct=is_corr)
                    sk = skill_map.get(q["skill"])
                    if sk:
                        QuestionSkill.objects.get_or_create(question=q_obj, skill=sk)
            assessment_by_topic[topic] = ass

        if master_only:
            call_command("createcachetable", verbosity=0)  # only does something when the DB cache is enabled
            self._create_admin()
            self.stdout.write(self.style.SUCCESS(
                f"PlacePilot is ready: {len(SKILLS_SEED)} skills, {len(ROLES_SEED)} job roles, "
                f"{Assessment.objects.filter(is_demo=False).count()} practice sets, {len(QUESTION_BANK)} questions."))
            return

        # 9. Seed 40 CSE 2027 demo students
        seeded = lambda i, mod: (i * 37 + 13) % mod
        dsa_ass = assessment_by_topic["DSA"]
        apt_ass = assessment_by_topic["Quantitative Aptitude"]
        oop_ass = assessment_by_topic["OOP"]
        dbms_ass = assessment_by_topic["DBMS"]

        riya_sp = None
        for idx, (first, last) in enumerate(STUDENT_NAMES):
            email = f"{first.lower()}.{last.lower()}@college.edu"
            is_riya = idx == 0
            u = ensure_user(email, first, last, "STUDENT", verified_by=admin)
            is_diploma = is_riya or (idx % 6 == 0)
            role = java_role if is_riya else [java_role, role_map["Python Developer"], role_map["Full Stack Developer"], se_role][idx % 4]

            sp, sp_created = StudentProfile.objects.get_or_create(
                user=u,
                defaults={
                    "department": cse,
                    "batch": cse_batch,
                    "enrollment_number": f"CSE27-{idx + 1:03d}",
                    "college_name": "PRPCEM College of Engineering",
                    "program": "B.Tech",
                    "current_year": 3,
                    "graduation_year": 2027,
                    "tenth_percentage": Decimal("82") if is_riya else Decimal(str(66 + seeded(idx + 3, 28))),
                    "twelfth_percentage": None if is_diploma else Decimal(str(64 + seeded(idx + 7, 30))),
                    "diploma_percentage": (Decimal("86") if is_riya else Decimal(str(68 + seeded(idx + 5, 25)))) if is_diploma else None,
                    "cgpa": Decimal("7.8") if is_riya else Decimal(str(round(6.1 + seeded(idx, 34) / 10, 2))),
                    "active_backlogs": 0 if is_riya else (1 if idx % 9 == 0 else 0),
                    "total_backlogs": 0 if is_riya else ((1 if idx % 9 == 0 else 0) + (2 if idx % 7 == 0 else 0)),
                    "target_role": role,
                    "hours_per_week": 10,
                    "phone": "9876543210" if is_riya else "",
                    "location": "Amravati, Maharashtra" if is_riya else "",
                    "github_url": "https://github.com/riya-demo" if is_riya else "",
                    "profile_completion": 100 if is_riya else (55 + seeded(idx, 40)),
                    "is_demo": True,
                },
            )
            if is_riya:
                riya_sp = sp

            if not sp_created:
                continue

            ensure_default_privacy_rows(sp)
            if is_riya or idx < 33:
                PrivacyPermission.objects.filter(
                    student=sp, permission_type__in=["ACADEMIC", "ASSESSMENT", "INTERVIEW", "PROJECT", "ROADMAP", "RESUME"]
                ).update(granted=True, granted_at=timezone.now())
            if is_riya or idx < 30:
                PrivacyPermission.objects.filter(student=sp, permission_type="READINESS").update(granted=True, granted_at=timezone.now())

            # Skills
            is_assessed = idx < 32
            if is_riya:
                StudentSkill.objects.create(student=sp, skill=skill_map["Java"], self_reported_level=3, assessed_level=3, assessed_question_count=8, effective_level=3, evidence_status="ASSESSED")
                StudentSkill.objects.create(student=sp, skill=skill_map["SQL and DBMS"], self_reported_level=3, assessed_level=3, assessed_question_count=8, effective_level=3, evidence_status="ASSESSED")
                StudentSkill.objects.create(student=sp, skill=skill_map["DSA"], self_reported_level=2, assessed_level=2, assessed_question_count=16, effective_level=2, evidence_status="ASSESSED")
                StudentSkill.objects.create(student=sp, skill=skill_map["OOP"], self_reported_level=4, assessed_level=4, assessed_question_count=8, effective_level=4, evidence_status="ASSESSED")
                StudentSkill.objects.create(student=sp, skill=skill_map["Spring Boot"], self_reported_level=1, effective_level=1, evidence_status="UNVERIFIED")
                StudentSkill.objects.create(student=sp, skill=skill_map["Git"], self_reported_level=2, effective_level=2, evidence_status="UNVERIFIED")
            elif is_assessed:
                dsa_lvl = 4 if idx % 3 == 0 else (2 if idx % 2 == 0 else 3)
                java_lvl = 4 if idx % 5 < 3 else 2
                oop_lvl = 3 if idx % 4 == 0 else 4
                sql_lvl = 3 if idx % 3 == 0 else 4
                apt_lvl = 2 if idx % 11 < 6 else 4
                for sk_name, lvl in [("DSA", dsa_lvl), ("Java", java_lvl), ("OOP", oop_lvl), ("SQL and DBMS", sql_lvl), ("Aptitude", apt_lvl)]:
                    StudentSkill.objects.create(student=sp, skill=skill_map[sk_name], self_reported_level=lvl, assessed_level=lvl, assessed_question_count=8, effective_level=lvl, evidence_status="ASSESSED")

            run_skill_gap_analysis(sp, role, trigger="ROLE_CHANGE")

            if is_assessed:
                tech_score = Decimal("82") if is_riya else Decimal(str(42 + seeded(idx, 46)))
                apt_score = Decimal("75") if is_riya else Decimal(str(44 + seeded(idx + 5, 44)))
                base_time = timezone.now() - timedelta(days=5)
                AssessmentAttempt.objects.create(
                    student=sp, assessment=dsa_ass, status="SUBMITTED", started_at=base_time,
                    deadline_at=base_time + timedelta(minutes=20), submitted_at=base_time + timedelta(minutes=14),
                    total_score=round(tech_score * Decimal("0.16"), 2), score_percentage=tech_score, accuracy_percentage=tech_score,
                    is_valid_for_readiness=True, time_taken_seconds=840,
                )
                AssessmentAttempt.objects.create(
                    student=sp, assessment=apt_ass, status="SUBMITTED", started_at=base_time,
                    deadline_at=base_time + timedelta(minutes=18), submitted_at=base_time + timedelta(minutes=13),
                    total_score=round(apt_score * Decimal("0.10"), 2), score_percentage=apt_score, accuracy_percentage=apt_score,
                    is_valid_for_readiness=True, time_taken_seconds=780,
                )
                if is_riya:
                    AssessmentAttempt.objects.create(
                        student=sp, assessment=oop_ass, status="SUBMITTED", started_at=base_time,
                        deadline_at=base_time + timedelta(minutes=15), submitted_at=base_time + timedelta(minutes=10),
                        total_score=Decimal("7"), score_percentage=Decimal("82"), accuracy_percentage=Decimal("82"),
                        is_valid_for_readiness=True, time_taken_seconds=600,
                    )
                    AssessmentAttempt.objects.create(
                        student=sp, assessment=dbms_ass, status="SUBMITTED", started_at=base_time,
                        deadline_at=base_time + timedelta(minutes=15), submitted_at=base_time + timedelta(minutes=11),
                        total_score=Decimal("6"), score_percentage=Decimal("82"), accuracy_percentage=Decimal("82"),
                        is_valid_for_readiness=True, time_taken_seconds=660,
                    )

                if is_riya or idx < 24:
                    isc = Decimal("72") if is_riya else Decimal(str(48 + seeded(idx + 11, 38)))
                    sess = InterviewSession.objects.create(
                        student=sp, interview_type="TECHNICAL", job_role=role, difficulty="MEDIUM", mode="TEXT",
                        planned_questions=5, status="COMPLETED", overall_score=isc, completed_at=timezone.now() - timedelta(days=3), is_demo=True,
                    )
                    InterviewReport.objects.create(
                        session=sess, overall_score=isc,
                        scores={"correctness": float(isc), "relevance": float(isc), "clarity": max(0, float(isc) - 2), "completeness": max(0, float(isc) - 3)},
                        strengths=["Structured explanation", "Clear core terminology"],
                        weaknesses=["Discuss edge cases and trade-offs explicitly"],
                        recommendations=["Practice 3 timed responses focusing on complexity trade-offs."],
                    )

                if is_riya or idx < 18:
                    psc = Decimal("80") if is_riya else Decimal(str(58 + seeded(idx + 3, 30)))
                    sub = ProjectSubmission.objects.create(
                        student=sp, project_name="PlacePilot API Service (Demo)",
                        repository_url="https://github.com/spring-projects/spring-petclinic",
                        repo_full_name="spring-projects/spring-petclinic",
                        description="RESTful backend API with validation and layered architecture.",
                        technology_stack="Java, Spring Boot, SQL", student_contribution="REST controllers and schema design",
                        category="Backend API", status="EVALUATED", is_demo=True,
                    )
                    ProjectEvaluation.objects.create(
                        submission=sub, documentation_score=Decimal("78"), architecture_score=Decimal("82"),
                        code_quality_score=Decimal("79"), technology_score=Decimal("80"), understanding_score=Decimal("81"),
                        overall_score=psc, summary="Clean layered REST application.", architecture_notes="Controller -> Service -> Repository",
                        technologies=["Java", "Spring Boot", "SQL"], feedback="Solid structure; expand integration tests.",
                        strengths=["Clear separation of concerns"], weaknesses=["Add negative-path API tests"],
                        limitations="Sample demo evaluation — repository was never cloned or executed.", ai_source="fallback",
                    )

                recalculate_and_save_readiness(sp)

            # Drive funnel proportions (40 -> 32 applied -> 22 apt -> 14 tech -> 8 hr -> 5 selected)
            if idx < 32:
                DriveApplication.objects.get_or_create(drive=drive, student=sp, defaults={"application_status": "APPLIED"})
                if idx < 22:
                    DriveStageResult.objects.update_or_create(stage=stages[0], student=sp, defaults={"status": "PASSED", "score": Decimal("74"), "updated_by": tpo})
                    if idx < 14:
                        DriveStageResult.objects.update_or_create(stage=stages[1], student=sp, defaults={"status": "PASSED", "score": Decimal("76"), "updated_by": tpo})
                        if idx < 8:
                            DriveStageResult.objects.update_or_create(stage=stages[2], student=sp, defaults={"status": "PASSED", "score": Decimal("79"), "updated_by": tpo})
                            DriveStageResult.objects.update_or_create(
                                stage=stages[3], student=sp,
                                defaults={"status": "PASSED" if idx < 5 else "FAILED", "score": Decimal("82") if idx < 5 else Decimal("52"), "updated_by": tpo},
                            )
                        else:
                            DriveStageResult.objects.update_or_create(stage=stages[2], student=sp, defaults={"status": "FAILED" if idx < 12 else "PENDING", "updated_by": tpo})
                    else:
                        DriveStageResult.objects.update_or_create(stage=stages[1], student=sp, defaults={"status": "FAILED" if idx < 20 else "PENDING", "updated_by": tpo})
                else:
                    DriveStageResult.objects.update_or_create(stage=stages[0], student=sp, defaults={"status": "FAILED" if idx < 29 else "WITHDRAWN", "updated_by": tpo})

        # Riya starter roadmap
        if riya_sp:
            rm = generate_roadmap(riya_sp, regenerate=False)
            first_tasks = list(rm.phases.first().tasks.all()[:2]) if rm.phases.exists() else []
            for t in first_tasks:
                t.status = "COMPLETED"
                t.completed_at = timezone.now()
                t.save(update_fields=["status", "completed_at"])
            recompute_roadmap_counts(rm)
            Notification.objects.get_or_create(
                user=riya_sp.user,
                title="Welcome to PlacePilot",
                defaults={"body": "Your account is verified. Explore Sample Tech Co (Demo) eligibility or continue your roadmap."},
            )

        # Training recommendations
        if not TrainingRecommendation.objects.exists():
            TrainingRecommendation.objects.create(
                skill=skill_map["DSA"], topic="DSA Problem Solving Bootcamp",
                reason="High proportion of CSE 2027 assessed students fall below required DSA level.",
                priority="HIGH", affected_students=21, assessed_students=32, gap_percentage=Decimal("65.6"),
                source="SYSTEM", status="SUGGESTED",
                suggested_activity="3-day hands-on workshop covering Sliding Window, Hashing, and Trees.",
                proposed_format="Workshop",
            )
            TrainingRecommendation.objects.create(
                skill=skill_map["Aptitude"], topic="Aptitude Speed & Accuracy Drills",
                reason="Notable drop-off observed at the Aptitude stage of Sample Tech Co (Demo).",
                priority="MEDIUM", affected_students=17, assessed_students=32, gap_percentage=Decimal("53.1"),
                source="SYSTEM", status="SUGGESTED",
                suggested_activity="Weekly 45-minute timed quantitative & logical drills.",
                proposed_format="Practice Series",
            )
            TrainingRecommendation.objects.create(
                skill=skill_map["SQL and DBMS"], topic="DBMS Indexing & Normalization Clinic",
                reason="Students lose marks on B-Tree trade-offs and 3NF during technical interviews.",
                priority="MEDIUM", affected_students=14, assessed_students=32, gap_percentage=Decimal("43.8"),
                source="FACULTY", status="SUGGESTED",
                suggested_activity="2-hour interactive lab with query execution plans.",
                proposed_format="Lab Session", submitted_by=faculty,
            )

        if not AuditLog.objects.filter(action="SEED_DEMO").exists():
            AuditLog.objects.create(
                actor=admin, action="SEED_DEMO", entity_type="Platform", entity_id="v2.0",
                description="Initialized PlacePilot demo environment with 40 CSE 2027 students and Sample Tech Co (Demo) drive.",
            )

        self.stdout.write(self.style.SUCCESS(f"Seeded PlacePilot demo data: {len(STUDENT_NAMES)} students, {len(QUESTION_BANK)} MCQs, 5 job roles, Sample Tech Co (Demo) drive."))
