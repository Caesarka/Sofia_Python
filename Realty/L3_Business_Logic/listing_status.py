"""Listing status rules: one place for the lifecycle of a real estate listing.

Stored statuses (realty.status column):
    inactive   - pending review: new or relisted, waiting for an admin to publish it
    active     - published and open for offers
    on_hold    - published, a deal is in progress
    sold       - published as sold (final)
    withdrawn  - taken off the site by the realtor or an admin

"expired" is not stored. An active listing becomes expired LISTING_TTL_DAYS after
it was published; it is calculated when the listing is read, so no scheduler is needed.

Lifecycle:
    pending --admin publish--> active --> on_hold <--> active
    active / on_hold --> sold (final)
    pending / active / on_hold --> withdrawn
    withdrawn / expired --relist--> pending --admin publish--> active (new 90 days)

Who does what:
    realtor (owner) - edits the listing and makes every status change (TRANSITIONS)
    admin           - moderates only: publishes pending listings, unpublishes
                      published ones (-> withdrawn) and may delete any listing;
                      an admin never edits a listing or sets on hold / sold
"""
from datetime import datetime, timedelta, timezone

LISTING_TTL_DAYS = 90

# Stored value for "pending review" (kept as 'inactive' so existing rows need no migration).
PENDING = "inactive"

# What the outside world (API, pages) calls each state.
EFFECTIVE_STATUSES = ("pending", "active", "on_hold", "sold", "withdrawn", "expired")
PUBLIC_STATUSES = ("active", "on_hold", "sold")

LABELS = {
    "pending": "Pending review",
    "active": "Active",
    "on_hold": "On hold",
    "sold": "Sold",
    "withdrawn": "Withdrawn",
    "expired": "Expired",
}

# Changes the owner (realtor) and admins may make, by current effective status.
# "pending" as a target means "relist": send it back to moderation.
TRANSITIONS = {
    "pending": ("withdrawn",),
    "active": ("on_hold", "sold", "withdrawn"),
    "on_hold": ("active", "sold", "withdrawn"),
    "sold": (),
    "withdrawn": ("pending",),
    "expired": ("pending",),
}

# Admin moderation. Only listings waiting for review can be published (the realtor
# relists withdrawn / expired ones first); publishing starts a new 90-day period.
ADMIN_PUBLISH_FROM = ("pending",)
# Published listings an admin can take off the site (they become withdrawn).
ADMIN_UNPUBLISH_FROM = PUBLIC_STATUSES

# Button text for each action, shared by all front ends through the API.
ACTION_LABELS = {
    "publish": "Publish",
    "unpublish": "Unpublish",
    "delete": "Delete",
    "active": "Back to active",
    "on_hold": "On hold",
    "sold": "Mark sold",
    "withdrawn": "Withdraw",
    "pending": "Relist",
}


def now_utc_naive() -> datetime:
    """SQLite keeps datetimes without a timezone; we always store UTC."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def expiry_cutoff() -> datetime:
    """Active listings published before this moment are expired."""
    return now_utc_naive() - timedelta(days=LISTING_TTL_DAYS)


def _naive(value):
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return None
    if isinstance(value, datetime) and value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def effective_status(status: str | None, published_at) -> str:
    if status in (None, PENDING):
        return "pending"
    if status == "active":
        published = _naive(published_at)
        if published is not None and published < expiry_cutoff():
            return "expired"
    return status if status in EFFECTIVE_STATUSES else "pending"


def stored_status(target: str) -> str:
    """Effective status name -> value written to the database."""
    return PENDING if target == "pending" else target


def owner_actions(effective: str) -> list[str]:
    return list(TRANSITIONS.get(effective, ()))


def admin_actions(effective: str) -> list[str]:
    """Moderation buttons only: no editing and no deal statuses for admins."""
    actions = []
    if effective in ADMIN_PUBLISH_FROM:
        actions.append("publish")
    if effective in ADMIN_UNPUBLISH_FROM:
        actions.append("unpublish")
    return actions + ["delete"]


def is_owner(realty, user: dict | None) -> bool:
    return bool(user) and realty.user_id == user.get("user_id")


def can_edit(realty, user: dict | None) -> bool:
    """Only the realtor who owns the listing edits it or changes its status."""
    return is_owner(realty, user)


def can_delete(realty, user: dict | None) -> bool:
    return is_owner(realty, user) or (bool(user) and user.get("role") == "admin")


def expires_at(status: str | None, published_at):
    if status != "active":
        return None
    published = _naive(published_at)
    return published + timedelta(days=LISTING_TTL_DAYS) if published else None
