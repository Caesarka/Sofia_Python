"""Admin panel logic: listing moderation and user management.

Used by both the REST API (L2_Api_Controllers/admin_controller.py) and the
server-rendered admin page (app.py), so every front end sees the same data.
"""
from L2_Api_Controllers.schemas.user_model import UserPublic
from L3_Business_Logic.realty_service import RealtyService, StatusChangeError
from L3_Business_Logic import listing_status as ls
import L4_Data_Access.db_sql as db_sql

USER_STATUSES = ("active", "inactive")


def _iso(value):
    """Dates come back from SQLite as datetime or str; the API always sends str."""
    if value is None:
        return None
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


class AdminService:
    def __init__(self, DBSession):
        self.DBSession = DBSession

    # ---- Listings ----

    def list_realties(self, status: str | None = None) -> list[dict]:
        """status: pending, active, on_hold, sold, withdrawn, expired, or None for all."""
        if status is not None and status not in ls.EFFECTIVE_STATUSES:
            raise ValueError(f"Unknown status '{status}'")
        realties = RealtyService(self.DBSession).get_all_realties_for_admin(status)
        result = []
        for r in realties:
            owner = r.owner
            result.append({
                "id": r.id,
                "title": r.title,
                "price": r.price,
                "city": r.city,
                "address": r.address,
                "image": r.image,
                "status": r.effective_status,
                "status_label": r.status_label,
                "created_at": _iso(r.created_at),
                "published_at": _iso(r.published_at),
                "expires_at": _iso(r.expires_at),
                # Buttons the admin can press for this listing, with their text.
                "actions": [{"action": a, "label": ls.ACTION_LABELS[a]} for a in ls.admin_actions(r.effective_status)],
                "owner": {"id": owner.id, "name": owner.name, "email": owner.email} if owner else None,
            })
        return result

    def count_pending(self) -> int:
        return len(RealtyService(self.DBSession).get_all_realties_for_admin("pending"))

    def publish_realty(self, realty_id: int) -> None:
        RealtyService(self.DBSession).publish_realty(realty_id)

    def unpublish_realty(self, realty_id: int) -> None:
        RealtyService(self.DBSession).unpublish_realty(realty_id)

    def apply_action(self, realty_id: int, action: str, admin: dict) -> None:
        """Moderation buttons. Admins never edit listings or set deal statuses."""
        if action == "publish":
            self.publish_realty(realty_id)
        elif action == "unpublish":
            self.unpublish_realty(realty_id)
        elif action == "delete":
            RealtyService(self.DBSession).delete_realty_as(realty_id, admin)
        else:
            raise StatusChangeError(f"Admins cannot '{action}' a listing")

    # ---- Users ----

    def list_users(self, query: str | None = None) -> list[dict]:
        users = db_sql.get_all_users_orm(self.DBSession)
        if query:
            q = query.strip().lower()
            users = [u for u in users if q in (u.name or "").lower() or q in (u.email or "").lower()]
        users = sorted(users, key=lambda u: u.id, reverse=True)
        return [UserPublic.model_validate(u).model_dump() for u in users]

    def set_user_blocked(self, admin_id: int, user_id: int, blocked: bool) -> None:
        if blocked and admin_id == user_id:
            raise ValueError("You cannot block your own account")
        db_sql.set_user_status_orm(self.DBSession, user_id, "inactive" if blocked else "active")
