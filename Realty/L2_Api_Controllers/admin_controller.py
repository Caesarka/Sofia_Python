from flask import request
from flask_restx import Namespace, Resource

from L4_Data_Access.orm.session import get_session
from L3_Business_Logic.admin_service import AdminService
from L3_Business_Logic.realty_service import StatusChangeError
from .auth.jwt_utils import jwt_required
from .auth.role_utils import role_required

ns_admin = Namespace("admin", description="Admin panel: listing moderation and users (admin only)")


@ns_admin.route("/realties")
class AdminRealtyList(Resource):
    @jwt_required()
    @role_required(['admin'])
    @ns_admin.doc(params={"status": "Optional filter: active or inactive"})
    def get(self):
        DBSession = get_session()
        try:
            return AdminService(DBSession).list_realties(request.args.get("status") or None), 200
        except ValueError as e:
            return {"message": str(e)}, 400
        finally:
            DBSession.close()


ADMIN_REALTY_ACTIONS = ("publish", "unpublish", "active", "on_hold", "sold", "withdrawn", "pending")


@ns_admin.route("/realties/<int:realty_id>/<string:action>")
@ns_admin.doc(params={"action": "publish, unpublish, or a target status: active, on_hold, sold, withdrawn, pending (relist)"})
class AdminRealtyAction(Resource):
    @jwt_required()
    @role_required(['admin'])
    def patch(self, realty_id, action):
        if action not in ADMIN_REALTY_ACTIONS:
            return {"message": f"Unknown action '{action}'"}, 400
        DBSession = get_session()
        try:
            service = AdminService(DBSession)
            if action == "unpublish":
                service.unpublish_realty(realty_id)
            else:
                service.apply_action(realty_id, action, request.user)
            return {"message": "OK"}, 200
        except KeyError:
            return {"message": f"Realty with id={realty_id} not found"}, 404
        except StatusChangeError as e:
            return {"message": str(e)}, 409
        finally:
            DBSession.close()


@ns_admin.route("/users")
class AdminUserList(Resource):
    @jwt_required()
    @role_required(['admin'])
    @ns_admin.doc(params={"q": "Optional search by name or email"})
    def get(self):
        DBSession = get_session()
        try:
            return AdminService(DBSession).list_users(request.args.get("q")), 200
        finally:
            DBSession.close()


def _set_blocked(user_id: int, blocked: bool):
    DBSession = get_session()
    try:
        AdminService(DBSession).set_user_blocked(request.user["user_id"], user_id, blocked)
        return {"message": "Blocked" if blocked else "Unblocked"}, 200
    except ValueError as e:
        return {"message": str(e)}, 400
    except KeyError:
        return {"message": f"User with id={user_id} not found"}, 404
    finally:
        DBSession.close()


@ns_admin.route("/users/<int:user_id>/block")
class AdminUserBlock(Resource):
    @jwt_required()
    @role_required(['admin'])
    def patch(self, user_id):
        return _set_blocked(user_id, blocked=True)


@ns_admin.route("/users/<int:user_id>/unblock")
class AdminUserUnblock(Resource):
    @jwt_required()
    @role_required(['admin'])
    def patch(self, user_id):
        return _set_blocked(user_id, blocked=False)
