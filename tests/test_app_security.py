import os
import tempfile
import unittest
from pathlib import Path

from app import create_app
from app.db import get_db
from werkzeug.security import generate_password_hash


class AppSecurityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.app = create_app({
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "SECRET_KEY": "test-only-secret-key",
            "SQLITE_PATH": str(base / "test.db"),
            "UPLOAD_FOLDER": str(base / "uploads"),
            "PROJECT_UPLOAD_FOLDER": str(base / "project_uploads"),
        })
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def add_user(self, username, role):
        with self.app.app_context():
            db = get_db()
            cur = db.execute(
                "INSERT INTO users (username,email,password_hash,role) VALUES (?,?,?,?)",
                (username, username + "@example.test", generate_password_hash("A-long-test-password-123!"), role),
            )
            db.commit()
            return cur.lastrowid

    def login_as(self, user_id):
        with self.client.session_transaction() as sess:
            sess["user_id"] = user_id

    def test_public_registration_never_grants_admin(self):
        response = self.client.post("/auth/register", data={
            "username": "newtester", "email": "newtester@example.test",
            "password": "A-long-test-password-123!", "role": "Admin",
        })
        self.assertIn(response.status_code, (302, 303))
        with self.app.app_context():
            user = get_db().execute("SELECT role FROM users WHERE username = ?", ("newtester",)).fetchone()
            self.assertEqual(user["role"], "Tester")

    def test_short_password_is_rejected(self):
        response = self.client.post("/auth/register", data={
            "username": "shortpass", "email": "short@example.test", "password": "1234567",
        })
        self.assertEqual(response.status_code, 200)
        with self.app.app_context():
            self.assertIsNone(get_db().execute("SELECT id FROM users WHERE username = ?", ("shortpass",)).fetchone())

    def test_logout_is_post_only(self):
        user_id = self.add_user("logoutuser", "Tester")
        self.login_as(user_id)
        self.assertEqual(self.client.get("/auth/logout").status_code, 405)
        self.assertIn(self.client.post("/auth/logout").status_code, (302, 303))

    def test_health_endpoint_checks_database(self):
        response = self.client.get("/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "ok")

    def test_login_attempts_are_rate_limited(self):
        for _ in range(8):
            self.client.post("/auth/login", data={"username": "unknown-user", "password": "incorrect"})
        response = self.client.post("/auth/login", data={"username": "unknown-user", "password": "incorrect"})
        self.assertIn(b"Too many sign-in attempts", response.data)

    def test_csrf_is_required_for_post_requests(self):
        base = Path(self.tmp.name)
        protected = create_app({
            "TESTING": True,
            "WTF_CSRF_ENABLED": True,
            "SECRET_KEY": "csrf-test-secret",
            "SQLITE_PATH": str(base / "csrf.db"),
            "UPLOAD_FOLDER": str(base / "csrf-uploads"),
            "PROJECT_UPLOAD_FOLDER": str(base / "csrf-project-uploads"),
        })
        client = protected.test_client()
        self.assertEqual(client.get("/auth/register").status_code, 200)
        response = client.post("/auth/register", data={
            "username": "csrfuser", "email": "csrf@example.test",
            "password": "A-long-test-password-123!",
        })
        self.assertEqual(response.status_code, 400)

    def test_deployment_detail_requires_project_access(self):
        admin_id = self.add_user("accessadmin", "Admin")
        outsider_id = self.add_user("outsider", "Developer")
        with self.app.app_context():
            db = get_db()
            project = db.execute("INSERT INTO projects(name,created_by) VALUES (?,?)", ("Private", admin_id))
            project_id = project.lastrowid
            db.execute("INSERT INTO project_members(project_id,user_id) VALUES (?,?)", (project_id, admin_id))
            release = db.execute("INSERT INTO releases(project_id,version_number,created_by) VALUES (?,?,?)", (project_id, "1.0.0", admin_id))
            release_id = release.lastrowid
            deployment = db.execute("INSERT INTO deployments(release_id,deployed_by,verification_token) VALUES (?,?,?)", (release_id, admin_id, "test-token"))
            deployment_id = deployment.lastrowid
            db.commit()
        self.login_as(outsider_id)
        response = self.client.get(f"/deploy/{deployment_id}")
        self.assertNotEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main()
