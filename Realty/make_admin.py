"""Give an existing account the admin role (or take it away).

Registration only allows buyer / realtor, so this is how a real admin is created:
1. register a normal account on the site;
2. run this script with that email.

Usage (from the Realty folder, with the virtual environment active):
    python make_admin.py you@example.com            # make admin
    python make_admin.py you@example.com --role realtor   # change back

The database is chosen the same way as for the app: DB_PATH environment variable,
or L4_Data_Access/database_orm.db by default. On the server, run it inside the app
container/environment so it uses the server database.
"""
import argparse
import sys

from sqlalchemy import update

from L4_Data_Access.orm.session import DB_PATH, get_session
from L4_Data_Access.models.user_model_orm import UserORM
import L4_Data_Access.db_sql as db_sql

ROLES = ("admin", "realtor", "buyer")


def main() -> int:
    parser = argparse.ArgumentParser(description="Set the role of an existing user.")
    parser.add_argument("email", help="email of an account that already exists")
    parser.add_argument("--role", default="admin", choices=ROLES, help="role to set (default: admin)")
    args = parser.parse_args()

    session = get_session()
    try:
        user = db_sql.get_user_by_email_orm(session, args.email)
        if user is None:
            print(f"No user with email {args.email} in {DB_PATH}. Register on the site first.")
            return 1
        if user.role == args.role:
            print(f"{args.email} already has the role '{args.role}'. Nothing to do.")
            return 0
        old_role = user.role
        session.execute(update(UserORM).where(UserORM.id == user.id).values(role=args.role))
        session.commit()
        print(f"{args.email}: role changed from '{old_role}' to '{args.role}' in {DB_PATH}.")
        print("Log out and log in again: the role is stored in the login token.")
        return 0
    finally:
        session.close()


if __name__ == "__main__":
    sys.exit(main())
