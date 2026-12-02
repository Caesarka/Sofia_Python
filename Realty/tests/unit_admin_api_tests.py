import gc
import os
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import update
from sqlalchemy.orm import close_all_sessions

from L4_Data_Access.models.realty_model_orm import RealtyORM

from L4_Data_Access.orm import session as orm_session
from L4_Data_Access.sql import session as sql_session
import L4_Data_Access.db_sql as db_sql
from L2_Api_Controllers.schemas.user_model import UserAuth

PASSWORD = "admin-test-password"


class AdminApiTests(unittest.TestCase):
    """Admin panel API: listing moderation and user blocking."""

    @classmethod
    def setUpClass(cls):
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
        close_all_sessions()
        if orm_session.engine:
            orm_session.engine.dispose()
        gc.collect()
        if os.path.exists(cls.temp_path):
            os.unlink(cls.temp_path)

    # ---- helpers ----

    def create_user(self, role, status="active"):
        email = f"{role}{uuid.uuid4().hex[:8]}@mail.com"
        session = orm_session.get_session()
        try:
            user = db_sql.register_user_orm(session, {
                "name": f"Test {role}", "email": email, "role": role, "status": status,
                "password": UserAuth.hash_password(PASSWORD),
            })
            return user.id, email
        finally:
            session.close()

    def login(self, email):
        client = self.app.test_client()
        resp = client.post("/api/user/login", json={"email": email, "password": PASSWORD})
        return client, resp

    def create_listing(self, owner_id, status="inactive"):
        session = orm_session.get_session()
        try:
            realty = db_sql.create_realty_orm(session, {
                "title": f"Listing {uuid.uuid4().hex[:6]}", "price": 100000, "city": "Toronto",
                "address": "1 Test St", "image": "", "status": status, "user_id": owner_id,
            })
            return realty.id
        finally:
            session.close()

    def setUp(self):
        self.admin_id, admin_email = self.create_user("admin")
        self.admin, resp = self.login(admin_email)
        self.assertEqual(resp.status_code, 200)

    # ---- access control ----

    def test_admin_endpoints_require_login(self):
        resp = self.app.test_client().get("/api/admin/users")
        self.assertEqual(resp.status_code, 401)

    def test_admin_endpoints_forbid_non_admins(self):
        _, email = self.create_user("buyer")
        buyer, _ = self.login(email)
        self.assertEqual(buyer.get("/api/admin/users").status_code, 403)
        self.assertEqual(buyer.get("/api/admin/realties").status_code, 403)

    # ---- moderation ----

    def test_publish_and_unpublish_listing(self):
        realtor_id, _ = self.create_user("realtor")
        realty_id = self.create_listing(realtor_id)

        pending = self.admin.get("/api/admin/realties?status=pending").get_json()
        item = next(r for r in pending if r["id"] == realty_id)
        self.assertEqual(item["owner"]["id"], realtor_id)
        self.assertEqual(item["status"], "pending")
        self.assertIn("publish", [a["action"] for a in item["actions"]])
        public_ids = [r["id"] for r in self.admin.get("/api/realty/").get_json()]
        self.assertNotIn(realty_id, public_ids)

        self.assertEqual(self.admin.patch(f"/api/admin/realties/{realty_id}/publish").status_code, 200)
        public_ids = [r["id"] for r in self.admin.get("/api/realty/").get_json()]
        self.assertIn(realty_id, public_ids)
        published = next(r for r in self.admin.get("/api/admin/realties?status=active").get_json()
                         if r["id"] == realty_id)
        self.assertIsNotNone(published["published_at"])

        self.assertEqual(self.admin.patch(f"/api/admin/realties/{realty_id}/unpublish").status_code, 200)
        public_ids = [r["id"] for r in self.admin.get("/api/realty/").get_json()]
        self.assertNotIn(realty_id, public_ids)
        withdrawn = [r["id"] for r in self.admin.get("/api/admin/realties?status=withdrawn").get_json()]
        self.assertIn(realty_id, withdrawn)

    def test_old_publish_endpoint_works(self):
        realtor_id, _ = self.create_user("realtor")
        realty_id = self.create_listing(realtor_id)
        self.assertEqual(self.admin.patch(f"/api/realty/{realty_id}/publish").status_code, 200)
        self.assertIn(realty_id, [r["id"] for r in self.admin.get("/api/realty/").get_json()])

    def test_publish_unknown_listing_returns_404(self):
        self.assertEqual(self.admin.patch("/api/admin/realties/999999/publish").status_code, 404)

    def test_invalid_status_filter_returns_400(self):
        self.assertEqual(self.admin.get("/api/admin/realties?status=whatever").status_code, 400)

    # ---- users ----

    def test_user_list_has_no_passwords_and_supports_search(self):
        _, email = self.create_user("buyer")
        users = self.admin.get(f"/api/admin/users?q={email}").get_json()
        self.assertEqual([u["email"] for u in users], [email])
        self.assertNotIn("password", users[0])

    def test_block_and_unblock_user(self):
        buyer_id, email = self.create_user("buyer")

        self.assertEqual(self.admin.patch(f"/api/admin/users/{buyer_id}/block").status_code, 200)
        _, resp = self.login(email)
        self.assertEqual(resp.status_code, 403)

        form = self.app.test_client().post("/api/user/login", data={"email": email, "password": PASSWORD})
        self.assertTrue(form.headers["Location"].endswith("/ssr/login?error=blocked"))

        self.assertEqual(self.admin.patch(f"/api/admin/users/{buyer_id}/unblock").status_code, 200)
        _, resp = self.login(email)
        self.assertEqual(resp.status_code, 200)

    def test_admin_cannot_block_self(self):
        resp = self.admin.patch(f"/api/admin/users/{self.admin_id}/block")
        self.assertEqual(resp.status_code, 400)

    def test_block_unknown_user_returns_404(self):
        self.assertEqual(self.admin.patch("/api/admin/users/999999/block").status_code, 404)

    # ---- SSR admin page ----

    def test_ssr_admin_page_for_admin(self):
        page = self.admin.get("/ssr/admin")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Admin panel", page.data)
        users_tab = self.admin.get("/ssr/admin?tab=users")
        self.assertIn(b"Search by name or email", users_tab.data)

    def test_ssr_admin_redirects_others(self):
        anonymous = self.app.test_client().get("/ssr/admin")
        self.assertTrue(anonymous.headers["Location"].endswith("/ssr/login"))
        _, email = self.create_user("buyer")
        buyer, _ = self.login(email)
        self.assertTrue(buyer.get("/ssr/admin").headers["Location"].endswith("/ssr/realties"))
        self.assertTrue(buyer.post("/ssr/admin/user/1/block").headers["Location"].endswith("/ssr/realties"))

    # ---- listing status lifecycle ----

    def published_listing(self):
        """A realtor (logged in) with one published listing."""
        realtor_id, email = self.create_user("realtor")
        realtor, _ = self.login(email)
        realty_id = self.create_listing(realtor_id)
        self.assertEqual(self.admin.patch(f"/api/admin/realties/{realty_id}/publish").status_code, 200)
        return realtor, realty_id

    def public(self, realty_id):
        return next((r for r in self.admin.get("/api/realty/").get_json() if r["id"] == realty_id), None)

    def set_status(self, client, realty_id, status):
        return client.patch(f"/api/realty/{realty_id}/status", json={"status": status})

    def test_realtor_moves_listing_through_on_hold_to_sold(self):
        realtor, realty_id = self.published_listing()
        self.assertEqual(self.public(realty_id)["effective_status"], "active")

        self.assertEqual(self.set_status(realtor, realty_id, "on_hold").status_code, 200)
        listing = self.public(realty_id)
        self.assertEqual((listing["effective_status"], listing["status_label"]), ("on_hold", "On hold"))

        self.assertEqual(self.set_status(realtor, realty_id, "active").status_code, 200)  # deal fell through
        self.assertEqual(self.set_status(realtor, realty_id, "sold").status_code, 200)
        listing = self.public(realty_id)
        self.assertEqual(listing["effective_status"], "sold")  # sold stays visible with a badge
        self.assertEqual(listing["actions"], [])               # final state
        self.assertEqual(self.set_status(realtor, realty_id, "active").status_code, 409)

    def test_withdraw_hides_listing_and_relist_sends_it_to_moderation(self):
        realtor, realty_id = self.published_listing()
        self.assertEqual(self.set_status(realtor, realty_id, "withdrawn").status_code, 200)
        self.assertIsNone(self.public(realty_id))

        self.assertEqual(self.set_status(realtor, realty_id, "pending").status_code, 200)  # relist
        pending = [r["id"] for r in self.admin.get("/api/admin/realties?status=pending").get_json()]
        self.assertIn(realty_id, pending)
        self.assertIsNone(self.public(realty_id))

    def test_listing_expires_after_90_days_and_can_be_relisted(self):
        realtor, realty_id = self.published_listing()
        session = orm_session.get_session()
        try:
            session.execute(update(RealtyORM).where(RealtyORM.id == realty_id)
                            .values(published_at=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=91)))
            session.commit()
        finally:
            session.close()

        self.assertIsNone(self.public(realty_id))
        expired = self.admin.get("/api/admin/realties?status=expired").get_json()
        item = next(r for r in expired if r["id"] == realty_id)
        self.assertEqual(item["status"], "expired")
        active_ids = [r["id"] for r in self.admin.get("/api/admin/realties?status=active").get_json()]
        self.assertNotIn(realty_id, active_ids)

        self.assertEqual(self.set_status(realtor, realty_id, "on_hold").status_code, 409)
        # Admin cannot bring it back by itself: the realtor relists first.
        self.assertEqual(self.admin.patch(f"/api/admin/realties/{realty_id}/publish").status_code, 409)
        self.assertEqual(self.set_status(realtor, realty_id, "pending").status_code, 200)
        self.assertEqual(self.admin.patch(f"/api/admin/realties/{realty_id}/publish").status_code, 200)
        self.assertEqual(self.public(realty_id)["effective_status"], "active")  # new 90 days

    def test_only_owner_changes_deal_status(self):
        _, realty_id = self.published_listing()
        _, other_email = self.create_user("realtor")
        other, _ = self.login(other_email)
        self.assertEqual(self.set_status(other, realty_id, "sold").status_code, 403)
        # Admins moderate but never set deal statuses
        self.assertEqual(self.set_status(self.admin, realty_id, "sold").status_code, 403)
        self.assertEqual(self.admin.patch(f"/api/admin/realties/{realty_id}/sold").status_code, 400)
        self.assertEqual(self.admin.patch(f"/api/admin/realties/{realty_id}/on_hold").status_code, 400)
        self.assertEqual(self.public(realty_id)["effective_status"], "active")

    def test_admin_actions_are_moderation_only(self):
        realtor_id, _ = self.create_user("realtor")
        pending_id = self.create_listing(realtor_id)
        _, active_id = self.published_listing()
        rows = {r["id"]: [a["action"] for a in r["actions"]]
                for r in self.admin.get("/api/admin/realties").get_json()}
        self.assertEqual(rows[pending_id], ["publish", "delete"])
        self.assertEqual(rows[active_id], ["unpublish", "delete"])

    def test_edit_and_delete_permissions(self):
        realtor, realty_id = self.published_listing()
        _, other_email = self.create_user("realtor")
        other, _ = self.login(other_email)

        # Only the owner edits
        self.assertEqual(other.patch(f"/api/realty/{realty_id}", json={"title": "Hacked"}).status_code, 403)
        self.assertEqual(self.admin.patch(f"/api/realty/{realty_id}", json={"title": "By admin"}).status_code, 403)
        self.assertEqual(realtor.patch(f"/api/realty/{realty_id}", json={"title": "Renovated"}).status_code, 200)
        self.assertEqual(self.public(realty_id)["title"], "Renovated")
        # Status cannot be smuggled through the edit endpoint
        self.assertEqual(realtor.patch(f"/api/realty/{realty_id}", json={"status": "sold"}).status_code, 403)
        # SSR edit page: admin is sent away
        self.assertTrue(self.admin.get(f"/ssr/realty/{realty_id}/edit").headers["Location"].endswith("/ssr/profile"))

        # Delete: another realtor cannot, the admin can
        self.assertEqual(other.delete(f"/api/realty/{realty_id}").status_code, 403)
        self.assertIsNotNone(self.public(realty_id))
        self.assertEqual(self.admin.delete(f"/api/realty/{realty_id}").status_code, 200)
        self.assertIsNone(self.public(realty_id))

    def test_owner_can_delete_and_admin_deletes_from_ssr_panel(self):
        realtor, own_id = self.published_listing()
        self.assertEqual(realtor.delete(f"/api/realty/{own_id}").status_code, 200)
        _, other_id = self.published_listing()
        self.assertEqual(self.admin.post(f"/ssr/admin/realty/{other_id}/delete").status_code, 302)
        self.assertIsNone(self.public(other_id))

    def test_invalid_transitions_are_rejected(self):
        realtor_id, email = self.create_user("realtor")
        realtor, _ = self.login(email)
        realty_id = self.create_listing(realtor_id)  # pending
        self.assertEqual(self.set_status(realtor, realty_id, "sold").status_code, 409)
        self.assertEqual(self.set_status(realtor, realty_id, "nonsense").status_code, 409)
        self.assertEqual(self.admin.patch(f"/api/admin/realties/{realty_id}/nonsense").status_code, 400)
        _, active_id = self.published_listing()
        self.assertEqual(self.admin.patch(f"/api/admin/realties/{active_id}/publish").status_code, 409)

    def test_ssr_realtor_status_form(self):
        realtor, realty_id = self.published_listing()
        resp = realtor.post(f"/ssr/realty/{realty_id}/status", data={"status": "on_hold"})
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(self.public(realty_id)["effective_status"], "on_hold")
        page = realtor.get("/ssr/profile")
        self.assertIn(b"On hold", page.data)

    def test_ssr_publish_form(self):
        realtor_id, _ = self.create_user("realtor")
        realty_id = self.create_listing(realtor_id)
        resp = self.admin.post(f"/ssr/admin/realty/{realty_id}/publish")
        self.assertEqual(resp.status_code, 302)
        self.assertIn(realty_id, [r["id"] for r in self.admin.get("/api/realty/").get_json()])


if __name__ == "__main__":
    unittest.main()
