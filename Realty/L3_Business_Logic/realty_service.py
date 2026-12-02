from datetime import datetime, timezone
from L2_Api_Controllers.schemas.realty_model import RealtyPatch, Realty
import L4_Data_Access.db_sql as db_sql
from L4_Data_Access.models.realty_model_orm import RealtyORM
from L3_Business_Logic import listing_status as ls


class StatusChangeError(ValueError):
    """The requested status change is not allowed from the current status."""


def decorate(realty):
    """Attach the calculated status info that the API and the pages show.

    These are plain Python attributes (not database columns), so marshalling and
    Jinja templates can read them like any other field.
    """
    if realty is None:
        return None
    effective = ls.effective_status(realty.status, realty.published_at)
    realty.effective_status = effective
    realty.status_label = ls.LABELS[effective]
    realty.actions = ls.owner_actions(effective)
    realty.expires_at = ls.expires_at(realty.status, realty.published_at)
    return realty


def decorate_all(realties):
    return [decorate(r) for r in realties]


class RealtyService:
    def __init__(self, DBSession):
        self.DBSession = DBSession

    def create_realty(self, realty_data: dict) -> RealtyORM:
        orm_model = db_sql.create_realty_orm(self.DBSession, realty_data)
        return orm_model
    
    def _get_existing(self, realty_id: int) -> RealtyORM:
        realty = db_sql.get_realty_orm(self.DBSession, realty_id)
        if realty is None or realty.is_deleted:
            raise KeyError(f"Realty with id={realty_id} not found")
        return realty

    def publish_realty(self, realty_id: int) -> None:
        """Admin moderation: make a pending / withdrawn / expired listing active for 90 days."""
        realty = decorate(self._get_existing(realty_id))
        if realty.effective_status not in ls.ADMIN_PUBLISH_FROM:
            raise StatusChangeError(f"Cannot publish a listing that is {realty.status_label.lower()}")
        patch_data = RealtyPatch(status='active', published_at=ls.now_utc_naive())
        db_sql.patch_realty_orm(self.DBSession, patch_data, realty_id)

    def unpublish_realty(self, realty_id: int) -> None:
        """Admin moderation: take a published listing off the site (becomes withdrawn)."""
        realty = decorate(self._get_existing(realty_id))
        if realty.effective_status not in ls.ADMIN_UNPUBLISH_FROM:
            raise StatusChangeError("Only published listings can be unpublished")
        db_sql.patch_realty_orm(self.DBSession, RealtyPatch(status='withdrawn'), realty_id)

    def change_status(self, realty_id: int, target: str, user: dict) -> None:
        """Status change by the realtor who owns the listing, e.g. active -> on_hold.

        Admins do not change deal statuses; they only publish / unpublish (moderation).
        """
        realty = decorate(self._get_existing(realty_id))
        if not ls.can_edit(realty, user):
            raise PermissionError("Only the realtor who owns this listing can change its status")
        if target not in realty.actions:
            raise StatusChangeError(
                f"Cannot change status from '{realty.effective_status}' to '{target}'"
            )
        db_sql.patch_realty_orm(self.DBSession, RealtyPatch(status=ls.stored_status(target)), realty_id)

    def get_for_edit(self, realty_id: int, user: dict) -> RealtyORM:
        """The listing, if this user may edit it (owner only); otherwise PermissionError."""
        realty = decorate(self._get_existing(realty_id))
        if not ls.can_edit(realty, user):
            raise PermissionError("Only the realtor who owns this listing can edit it")
        return realty

    def delete_realty_as(self, realty_id: int, user: dict) -> None:
        """Delete a listing: the owner or an admin (moderation)."""
        realty = self._get_existing(realty_id)
        if not ls.can_delete(realty, user):
            raise PermissionError("You can only delete your own listings")
        db_sql.delete_realty_orm(self.DBSession, realty_id)

    def get_all_realties_for_admin(self, status: str | None = None) -> list[RealtyORM]:
        """status is an effective status name (pending, active, ..., expired) or None for all."""
        return decorate_all(db_sql.get_all_realties_admin_orm(self.DBSession, status, ls.expiry_cutoff()))

    #def get_realties(self, role: str):
    #    
    #    by_roles = {
    #        'buyer': {
    #            'status':1,
    #            "published_at": "now"
    #        }
    #    }
    #    
    #    get_data = Realty(**by_roles[role])

    def get_realty(self, realty_id: int):
        realty = db_sql.get_realty_orm(self.DBSession, realty_id)
        return decorate(realty)

    def get_active_realty(self, user_id: int, realty_id: int):
        realty = db_sql.get_active_realty_orm(self.DBSession, user_id, realty_id)
        return realty
    
    def get_all_active_realties(self):
        """Public list: active (not expired), on hold and sold listings."""
        realties = db_sql.get_public_realties_orm(self.DBSession, ls.expiry_cutoff())
        return decorate_all(realties)

    def get_my_realties(self, user_id: int, status: str | None = None, is_deleted: bool | None = None):
        filters = [RealtyORM.user_id == user_id]

        if status is not None:
            filters.append(RealtyORM.status == status)
        if is_deleted is not None:
            filters.append(RealtyORM.is_deleted == is_deleted)

        realties = db_sql.get_my_active_realties_orm(self.DBSession, user_id, filters)
        return decorate_all(realties)

    def get_saved_realties(self, user_id: int) -> list[RealtyORM]:
        return decorate_all(db_sql.get_saved_realties_orm(self.DBSession, user_id))
    
    def follow_realty(self, user_id: int, realty_id: int):
        realty = db_sql.get_realty_orm(self.DBSession, realty_id)
        if not realty:
            raise KeyError("Realty not found")
        if db_sql.is_followed_realty_orm(self.DBSession, user_id, realty_id):
            raise ValueError("Realty already in favorites")
        
        db_sql.follow_realty_orm(self.DBSession, user_id, realty_id)
    
    def unfollow_realty(self, user_id: int, realty_id: int):
        realty = db_sql.get_realty_orm(self.DBSession, realty_id)
        if not realty:
            raise KeyError("Realty not found")
        if not db_sql.is_followed_realty_orm(self.DBSession, user_id, realty_id):
            raise ValueError("Realty has not been followed yet")
        
        db_sql.unfollow_realty_orm(self.DBSession, user_id, realty_id)

    def patch_realty(self, realty: RealtyPatch, realty_id: int):
        db_sql.patch_realty_orm(self.DBSession, realty, realty_id)
    
    def replace_realty(self, realty: Realty, realty_id: int):
        db_sql.replace_realty_orm(self.DBSession, realty, realty_id)

    def delete_realty(self, realty_id: int) -> bool:
        is_deleted = db_sql.delete_realty_orm(self.DBSession, realty_id)
        return is_deleted

