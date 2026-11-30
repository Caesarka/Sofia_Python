import gc
import hashlib
import os
import tempfile
import unittest
import uuid

from sqlalchemy.orm import close_all_sessions

from L4_Data_Access.orm import session as orm_session
from L4_Data_Access.sql import session as sql_session
import L4_Data_Access.db_sql as db_sql
from L2_Api_Controllers.schemas.user_model import UserAuth


class UserApiPasswordTests(unittest.TestCase):
    """The user API must never return the password hash."""

    @classmethod
    def setUpClass(cls):
        # Point both data layers at a throwaway database before the app is imported.
        db_fd, cls.temp_path = tempfile.mkstemp()
        os.close(db_fd)
        sql_session.DB_PATH = cls.temp_path
        orm_session.DB_PATH = cls.temp_path
        orm_session.DATABASE_URL = f"sqlite:///{cls.temp_path}"
        orm_session.engine = None
        orm_session.session_factory = None
        sql_session.init_db_if_needed_v1()
        orm_session.init_db_if_needed_v2()

        from app import app
        app.config["TESTING"] = True
        cls.app = app

    @classmethod
    def tearDownClass(cls):
        # Controllers do not always close their sessions; release them so Windows can delete the file.
        close_all_sessions()
        if orm_session.engine:
            orm_session.engine.dispose()
        gc.collect()
        if os.path.exists(cls.temp_path):
            os.unlink(cls.temp_path)

    def setUp(self):
        self.client = self.app.test_client()
        self.email = f"user{uuid.uuid4().hex[:8]}@mail.com"
        self.password = "secret-password-123"

    def register_and_login(self):
        resp = self.client.post("/api/user/register", json={
            "name": "Test User",
            "email": self.email,
            "password": self.password,
            "role": "buyer",
        })
        self.assertEqual(resp.status_code, 201)
        login = self.client.post("/api/user/login", json={"email": self.email, "password": self.password})
        self.assertEqual(login.status_code, 200)
        return resp

    def test_register_response_has_no_password(self):
        resp = self.register_and_login()
        self.assertNotIn("password", resp.get_json())

    def test_profile_response_has_no_password(self):
        self.register_and_login()
        resp = self.client.get("/api/user/profile")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertNotIn("password", data)
        self.assertEqual(data["email"], self.email)
        self.assertEqual(data["role"], "buyer")

    def test_user_detail_response_has_no_password(self):
        self.register_and_login()
        user_id = self.client.get("/api/user/profile").get_json()["id"]
        resp = self.client.get(f"/api/user/{user_id}")
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn("password", resp.get_json())

    # ---- SSR login form: errors go back to the login page, not raw JSON ----

    def test_form_login_wrong_password_redirects_with_message(self):
        self.register_and_login()
        resp = self.client.post("/api/user/login", data={"email": self.email, "password": "wrong"})
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(resp.headers["Location"].endswith("/ssr/login?error=invalid"))

        page = self.client.get("/ssr/login?error=invalid")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Incorrect email or password", page.data)

    def test_form_login_missing_fields_redirects_with_message(self):
        resp = self.client.post("/api/user/login", data={})
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(resp.headers["Location"].endswith("/ssr/login?error=missing"))

    def test_json_login_wrong_password_still_returns_401(self):
        self.register_and_login()
        resp = self.client.post("/api/user/login", json={"email": self.email, "password": "wrong"})
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.get_json()["message"], "Invalid credentials")

    def test_login_page_without_error_shows_no_alert(self):
        page = self.client.get("/ssr/login")
        self.assertEqual(page.status_code, 200)
        self.assertNotIn(b'role="alert"', page.data)

    # ---- Password storage ----

    def stored_hash(self, email):
        session = orm_session.get_session()
        try:
            return db_sql.get_user_by_email_orm(session, email).password
        finally:
            session.close()

    def test_new_password_is_salted_pbkdf2(self):
        first = UserAuth.hash_password("same-password-1")
        second = UserAuth.hash_password("same-password-1")
        self.assertTrue(first.startswith("$pbkdf2-sha256$"))
        self.assertNotEqual(first, second)  # random salt: same password, different hashes
        self.assertEqual(UserAuth.verify_password("same-password-1", first), (True, None))
        self.assertFalse(UserAuth.verify_password("wrong-password", first)[0])

    def test_registration_stores_pbkdf2_hash(self):
        self.register_and_login()
        stored = self.stored_hash(self.email)
        self.assertTrue(stored.startswith("$pbkdf2-sha256$"))
        self.assertNotIn(self.password, stored)

    def test_legacy_sha256_user_can_log_in_and_hash_is_upgraded(self):
        legacy_hash = hashlib.sha256(self.password.encode()).hexdigest()
        session = orm_session.get_session()
        try:
            db_sql.register_user_orm(session, {
                "name": "Legacy User", "email": self.email, "password": legacy_hash, "role": "buyer",
            })
        finally:
            session.close()

        wrong = self.client.post("/api/user/login", json={"email": self.email, "password": "not-the-password"})
        self.assertEqual(wrong.status_code, 401)
        self.assertEqual(self.stored_hash(self.email), legacy_hash)  # failed login changes nothing

        ok = self.client.post("/api/user/login", json={"email": self.email, "password": self.password})
        self.assertEqual(ok.status_code, 200)
        upgraded = self.stored_hash(self.email)
        self.assertTrue(upgraded.startswith("$pbkdf2-sha256$"))

        again = self.client.post("/api/user/login", json={"email": self.email, "password": self.password})
        self.assertEqual(again.status_code, 200)  # still works with the new hash

    def test_short_password_is_rejected_on_registration(self):
        resp = self.client.post("/api/user/register", json={
            "name": "Short", "email": self.email, "password": "1234567", "role": "buyer",
        })
        self.assertEqual(resp.status_code, 422)
        session = orm_session.get_session()
        try:
            self.assertIsNone(db_sql.get_user_by_email_orm(session, self.email))
        finally:
            session.close()


if __name__ == "__main__":
    unittest.main()
