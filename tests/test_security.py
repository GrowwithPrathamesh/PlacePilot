"""Authentication, authorization, session and upload security checks."""
import io

from django.core.cache import cache
from django.core.management import call_command
from django.test import Client, TestCase
from rest_framework.test import APIClient

API = "/api/v1"
PW = "PlacePilot@2026"
PROTECTED_PAGES = ["/student/dashboard", "/student/profile", "/tpo/dashboard", "/faculty/dashboard",
                   "/manage/dashboard", "/manage/users"]
PROTECTED_APIS = ["/students/dashboard/", "/students/profile/", "/tpo/dashboard/", "/tpo/students/", "/faculty/dashboard/",
                  "/manage/dashboard/", "/manage/users/", "/manage/audit-logs/", "/readiness/current/", "/interviews/"]


def login(email, password=PW, client=None):
    cache.clear()
    c = client or APIClient()
    r = c.post(f"{API}/auth/login/", {"email": email, "password": password}, format="json")
    assert r.status_code == 200, r.content
    return c


class SecurityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def test_anonymous_cannot_open_protected_pages_or_apis(self):
        c = Client()
        for url in PROTECTED_PAGES:
            r = c.get(url)
            self.assertEqual(r.status_code, 302, url)
            self.assertTrue(r["Location"].startswith("/login"), url)
        a = APIClient()
        for path in PROTECTED_APIS:
            self.assertIn(a.get(API + path).status_code, (401, 403), path)

    def test_role_boundaries_on_pages_and_apis(self):
        student = login("riya.deshmukh@college.edu")
        for path in ("/tpo/dashboard/", "/faculty/dashboard/", "/manage/dashboard/", "/manage/users/"):
            self.assertEqual(student.get(API + path).status_code, 403, path)
        tpo = login("tpo@placepilot.edu")
        for path in ("/students/dashboard/", "/manage/users/", "/faculty/dashboard/"):
            self.assertEqual(tpo.get(API + path).status_code, 403, path)
        faculty = login("faculty@placepilot.edu")
        self.assertEqual(faculty.get(API + "/tpo/dashboard/").status_code, 403)
        # server-side page guard
        web = Client()
        web.post(f"{API}/auth/login/", {"email": "riya.deshmukh@college.edu", "password": PW}, content_type="application/json")
        self.assertEqual(web.get("/student/dashboard").status_code, 200)
        self.assertEqual(web.get("/tpo/dashboard").status_code, 302)
        self.assertEqual(web.get("/manage/dashboard").status_code, 302)

    def test_logout_invalidates_session_and_back_button_gets_nothing(self):
        cache.clear()
        web = Client()
        r = web.post(f"{API}/auth/login/", {"email": "riya.deshmukh@college.edu", "password": PW}, content_type="application/json")
        self.assertEqual(r.status_code, 200)
        old_session = web.cookies["sessionid"].value
        page = web.get("/student/dashboard")
        self.assertEqual(page.status_code, 200)
        self.assertIn("no-store", page["Cache-Control"])
        self.assertIn("no-store", web.get(f"{API}/students/dashboard/")["Cache-Control"])

        out = web.post(f"{API}/auth/logout/", content_type="application/json")
        self.assertEqual(out.status_code, 200)
        self.assertEqual(web.cookies["sessionid"].value, "")
        self.assertEqual(web.get("/student/dashboard").status_code, 302)
        self.assertIn(web.get(f"{API}/students/dashboard/").status_code, (401, 403))

        replay = Client()
        replay.cookies["sessionid"] = old_session        # a stolen/old cookie must be dead
        self.assertEqual(replay.get("/student/dashboard").status_code, 302)
        self.assertIn(replay.get(f"{API}/students/dashboard/").status_code, (401, 403))

    def test_session_key_changes_on_login(self):
        cache.clear()
        web = Client()
        web.get(f"{API}/auth/csrf/")
        web.session.save()
        before = web.cookies.get("sessionid")
        web.post(f"{API}/auth/login/", {"email": "tpo@placepilot.edu", "password": PW}, content_type="application/json")
        self.assertNotEqual(before.value if before else None, web.cookies["sessionid"].value)

    def test_csrf_is_enforced_for_logged_in_writes(self):
        cache.clear()
        c = APIClient(enforce_csrf_checks=True)
        c.get(f"{API}/auth/csrf/")
        token = c.cookies["csrftoken"].value
        r = c.post(f"{API}/auth/login/", {"email": "riya.deshmukh@college.edu", "password": PW}, format="json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(r.status_code, 200, r.content)
        token = c.cookies["csrftoken"].value
        self.assertEqual(c.patch(f"{API}/students/profile/", {"phone": "9999999999"}, format="json").status_code, 403)
        self.assertEqual(c.patch(f"{API}/students/profile/", {"phone": "9999999999"}, format="json", HTTP_X_CSRFTOKEN=token).status_code, 200)

    def test_wrong_password_message_does_not_reveal_account(self):
        cache.clear()
        a = APIClient().post(f"{API}/auth/login/", {"email": "tpo@placepilot.edu", "password": "bad"}, format="json")
        b = APIClient().post(f"{API}/auth/login/", {"email": "nobody@x.edu", "password": "bad"}, format="json")
        self.assertEqual(a.status_code, b.status_code)
        self.assertEqual(a.json()["message"], b.json()["message"])

    def test_login_is_rate_limited(self):
        cache.clear()
        codes = [APIClient().post(f"{API}/auth/login/", {"email": "tpo@placepilot.edu", "password": "bad"}, format="json").status_code
                 for _ in range(14)]
        self.assertIn(429, codes)
        cache.clear()

    def test_resume_upload_validation(self):
        c = login("riya.deshmukh@college.edu")
        fake = io.BytesIO(b"this is not a pdf at all")
        fake.name = "resume.pdf"
        self.assertEqual(c.post(f"{API}/students/resume/upload/", {"file": fake}, format="multipart").status_code, 400)
        exe = io.BytesIO(b"%PDF-1.4 fake")
        exe.name = "resume.exe"
        self.assertEqual(c.post(f"{API}/students/resume/upload/", {"file": exe}, format="multipart").status_code, 400)
        big = io.BytesIO(b"%PDF-1.4" + b"0" * (6 * 1024 * 1024))
        big.name = "big.pdf"
        self.assertEqual(c.post(f"{API}/students/resume/upload/", {"file": big}, format="multipart").status_code, 400)

    def test_password_reset_request_does_not_reveal_accounts(self):
        cache.clear()
        a = APIClient().post(f"{API}/auth/forgot-password/", {"email": "tpo@placepilot.edu"}, format="json")
        cache.clear()
        b = APIClient().post(f"{API}/auth/forgot-password/", {"email": "ghost@x.edu"}, format="json")
        self.assertEqual((a.status_code, a.json()["message"]), (b.status_code, b.json()["message"]))
