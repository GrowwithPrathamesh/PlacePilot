"""Run:  python manage.py test      (checks login, register, approval and every main page/API)"""
from django.test import TestCase
from rest_framework.test import APIClient
from django.core.management import call_command

PW = "PlacePilot@2026"
API = "/api/v1"
GETS = {
    "riya.deshmukh@college.edu": ["/students/dashboard/", "/students/profile/", "/skills/gap-analysis/", "/roadmaps/",
                                  "/assessments/", "/companies/", "/drives/", "/interviews/", "/readiness/current/",
                                  "/privacy/permissions/"],
    "tpo@placepilot.edu": ["/tpo/dashboard/", "/tpo/students/", "/tpo/skill-gaps/", "/tpo/bottlenecks/", "/tpo/drives/"],
    "faculty@placepilot.edu": ["/faculty/dashboard/", "/faculty/students/", "/faculty/skill-gaps/"],
    "admin@placepilot.edu": ["/manage/dashboard/", "/manage/pending-users/", "/manage/users/", "/manage/audit-logs/"],
}


class SmokeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def setUp(self):
        from django.core.cache import cache
        cache.clear()      # reset login rate-limit counter

    def login(self, email, pw=PW):
        c = APIClient()
        r = c.post(f"{API}/auth/login/", {"email": email, "password": pw}, format="json")
        return c, r

    def test_register_pending_then_admin_approves_then_login(self):
        c = APIClient()
        r = c.post(f"{API}/auth/register/", {
            "first_name": "New", "last_name": "Student", "email": "new.student@college.edu", "role": "STUDENT",
            "department_id": 1, "enrollment_number": "EN-1", "graduation_year": 2027, "employee_id": "",
            "password": "Strong#Pass1", "confirm_password": "Strong#Pass1"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        _, r = self.login("new.student@college.edu", "Strong#Pass1")
        self.assertEqual(r.json()["data"]["account_status"], "PENDING")
        admin, _ = self.login("admin@placepilot.edu")
        pend = admin.get(f"{API}/manage/pending-users/").json()["data"]
        rows = pend.get("results", pend.get("users", pend))
        uid = next(u["id"] for u in rows if u["email"] == "new.student@college.edu")
        self.assertEqual(admin.post(f"{API}/manage/users/{uid}/verify/", {}, format="json").status_code, 200)
        _, r = self.login("new.student@college.edu", "Strong#Pass1")
        self.assertEqual(r.json()["data"]["account_status"], "ACTIVE")

    def test_wrong_password_rejected(self):
        _, r = self.login("tpo@placepilot.edu", "wrong")
        self.assertEqual(r.status_code, 401)

    def test_every_role_endpoint_works(self):
        for email, paths in GETS.items():
            c, r = self.login(email)
            self.assertEqual(r.status_code, 200, email)
            for p in paths:
                resp = c.get(API + p)
                self.assertLess(resp.status_code, 400, f"{email} {p} -> {resp.status_code} {resp.content[:200]}")

    def test_pages_load(self):
        for url in ["/", "/login", "/register", "/forgot-password", "/css/main.css", "/js/api.js", "/img/logo.png"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)


class FacultyBatchTests(TestCase):
    """Admin assigns faculty to a batch -> faculty sees that batch's students, students see their faculty."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def test_assignment_visible_both_ways(self):
        from django.core.cache import cache
        cache.clear()
        def reg(c, **kw):
            base = {"last_name": "X", "department_id": 1, "enrollment_number": "", "graduation_year": 2027, "employee_id": "",
                    "password": "Strong#Pass1", "confirm_password": "Strong#Pass1"}
            base.update(kw)
            self.assertEqual(c.post(f"{API}/auth/register/", base, format="json").status_code, 201)
        c = APIClient()
        reg(c, first_name="Fac", email="f1@college.edu", role="FACULTY", employee_id="E1")
        reg(c, first_name="Stu", email="s1@college.edu", role="STUDENT", enrollment_number="E1", graduation_year=2029)
        admin = APIClient(); admin.post(f"{API}/auth/login/", {"email": "admin@placepilot.edu", "password": PW}, format="json")
        pend = admin.get(f"{API}/manage/pending-users/").json()["data"]
        for u in pend.get("results", pend.get("users", pend)):
            if u["email"] in ("f1@college.edu", "s1@college.edu"):
                admin.post(f"{API}/manage/users/{u['id']}/verify/", {}, format="json")
        fac_id = next(f["id"] for f in admin.get(f"{API}/manage/faculty-assignments/").json()["data"]["faculty"] if f["email"] == "f1@college.edu")
        batches = admin.get(f"{API}/manage/batches/").json()["data"]["results"]
        bid = next(b["id"] for b in batches if b["graduation_year"] == 2029)
        admin.post(f"{API}/manage/faculty-assignments/", {"faculty_id": fac_id, "batch_id": bid}, format="json")
        cache.clear()
        fac = APIClient(); fac.post(f"{API}/auth/login/", {"email": "f1@college.edu", "password": "Strong#Pass1"}, format="json")
        names = [s["email"] for s in fac.get(f"{API}/faculty/students/").json()["data"]["results"]]
        self.assertIn("s1@college.edu", names)
        stu = APIClient(); stu.post(f"{API}/auth/login/", {"email": "s1@college.edu", "password": "Strong#Pass1"}, format="json")
        self.assertEqual(stu.get(f"{API}/students/dashboard/").json()["data"]["my_faculty"][0]["email"], "f1@college.edu")

    def test_admin_can_change_student_batch(self):
        from django.core.cache import cache
        cache.clear()
        admin = APIClient(); admin.post(f"{API}/auth/login/", {"email": "admin@placepilot.edu", "password": PW}, format="json")
        users = admin.get(f"{API}/manage/users/?q=riya.deshmukh").json()["data"]["results"]
        uid = users[0]["id"]
        batches = admin.get(f"{API}/manage/batches/").json()["data"]["results"]
        other = next(b for b in batches if b["id"] != users[0]["batch"]["id"])
        r = admin.patch(f"{API}/manage/users/{uid}/batch/", {"batch_id": other["id"]}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["data"]["user"]["batch"]["id"], other["id"])


class RealWorldSetupTests(TestCase):
    def test_setup_platform_creates_only_master_data_and_admin(self):
        from django.core.cache import cache
        from django.test import override_settings
        from apps.accounts.models import User
        cache.clear()
        with override_settings(ADMIN_EMAIL="boss@college.edu", ADMIN_PASSWORD="Boss#Pass123"):
            call_command("setup_platform", verbosity=0)
        self.assertEqual(list(User.objects.values_list("email", "role")), [("boss@college.edu", "ADMIN")])
        c = APIClient()
        r = c.post(f"{API}/auth/login/", {"email": "boss@college.edu", "password": "Boss#Pass123"}, format="json")
        self.assertEqual(r.status_code, 200)

    def test_resume_analysis_works_without_ai_key(self):
        from ai_services.fallbacks import fallback_resume
        call_command("setup_platform", verbosity=0)
        text = ("Riya D\nEDUCATION\nB.E. Computer Engineering, 2027, CGPA 7.8\nSKILLS\nJava, Python, SQL, Django, Git\n"
                "PROJECTS\nPlacePilot - AI placement coach built with Django\nCERTIFICATIONS\nJava - NPTEL\n")
        out = fallback_resume({"resume_text": text, "target_role": "Java Backend Developer"})
        self.assertIn("Java", out["technical_skills"])
        self.assertEqual(out["projects"][0]["name"], "PlacePilot")
        self.assertTrue(out["certifications"])


class StudentOnboardingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("setup_platform", verbosity=0)

    def _make(self, email, role, **extra):
        from django.core.cache import cache
        cache.clear()
        c = APIClient()
        base = {"first_name": "A", "last_name": "B", "email": email, "role": role, "department_id": 1, "graduation_year": 2027,
                "password": "Strong#Pass1", "confirm_password": "Strong#Pass1"}
        base.update(extra)
        self.assertEqual(c.post(f"{API}/auth/register/", base, format="json").status_code, 201)
        from apps.accounts.models import User
        User.objects.filter(email=email).update(account_status="ACTIVE", is_active=True)
        cache.clear()
        c.post(f"{API}/auth/login/", {"email": email, "password": "Strong#Pass1"}, format="json")
        return c

    def test_tpo_has_no_department(self):
        from apps.accounts.models import TPOProfile
        self._make("tpo1@c.edu", "TPO", employee_id="T1")
        self.assertIsNone(TPOProfile.objects.get(user__email="tpo1@c.edu").department_id)

    def test_profile_marks_semesters_projects_and_role(self):
        c = self._make("stu1@c.edu", "STUDENT", enrollment_number="E9")
        r = c.patch(f"{API}/students/profile/", {
            "tenth_percentage": 82, "education_path": "DIPLOMA", "diploma_percentage": 86, "cgpa": 7.8,
            "active_backlogs": 0, "total_backlogs": 0, "semester_sgpa": {"3": 7.5, "4": 8.1},
            "certifications": ["Java - NPTEL"], "projects": [{"name": "PlacePilot", "tech": "Django", "description": "x", "link": "https://github.com/a/b"}],
            "preferred_companies": "TCS"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        p = r.json()["data"]["profile"]
        self.assertEqual(p["semester_sgpa"], {"3": 7.5, "4": 8.1})
        self.assertEqual(p["projects"][0]["name"], "PlacePilot")
        self.assertEqual(p["education_path"], "DIPLOMA")
        # interview needs a target role; after choosing one it works
        body = {"interview_type": "TECHNICAL", "difficulty": "MEDIUM", "planned_questions": 3, "mode": "TEXT"}
        self.assertEqual(c.post(f"{API}/interviews/start/", body, format="json").status_code, 400)
        role_id = c.get(f"{API}/job-roles/").json()["data"]["results"][0]["id"]
        self.assertEqual(c.post(f"{API}/students/target-role/", {"job_role_id": role_id}, format="json").status_code, 200)
        self.assertEqual(c.post(f"{API}/interviews/start/", body, format="json").status_code, 201)
        steps = c.get(f"{API}/students/dashboard/").json()["data"]["getting_started"]
        self.assertTrue(next(x for x in steps if x["key"] == "role")["done"])
