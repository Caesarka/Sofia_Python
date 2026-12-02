from datetime import datetime
from flask_restx import Resource
from flask import request
from L4_Data_Access.orm.session import get_session
from L3_Business_Logic.realty_service import RealtyService, StatusChangeError
from L2_Api_Controllers.schemas.realty_model import Realty, RealtyPatch
from L2_Api_Controllers.realty_api_model import ns_realty, realty_model
from .auth.jwt_utils import jwt_required
from .auth.role_utils import role_required
from pydantic import ValidationError
import L4_Data_Access.db_sql as db_sql

@ns_realty.route("/")
class RealtyList(Resource):
    #@jwt_required()
    #@role_required(['realtor', 'admin', 'buyer'])
    @ns_realty.marshal_list_with(realty_model)
    def get(self):
        DBSession = get_session()
        #user = request.user
        #user_id = user["user_id"]
        #user_role = user["role"]

        #if user_role == 'buyer':
        #    realties = RealtyService(DBSession).get_all_active_realties()

        #elif user_role == 'realtor':
        #    realties = RealtyService(DBSession).get_my_realties(user_id)

        #else:
        #    realties = db_sql.get_all_realties()
        try:
            realties = RealtyService(DBSession).get_all_active_realties()
            return realties, 200
        finally:
            DBSession.close()  # return the DB connection to the pool
    
    @jwt_required()
    @role_required(['realtor', 'admin'])
    @ns_realty.expect(realty_model, validate=True)
    @ns_realty.marshal_with(realty_model)
    def post(self):
        DBSession = get_session()
        try:
            user_id = request.user["user_id"]
            realty_data = request.json
            print(realty_data)
            realty_data["user_id"] = user_id

            try:
                new_realty = RealtyService(DBSession).create_realty(realty_data)

            except ValidationError as e:
                return {"error": e.errors()}, 400
            
            return new_realty, 201

        except ValidationError as e:
            print("Unexpected error:", e)
            return {"message": "Internal server error"}, 500
        
        finally:
            DBSession.close()


@ns_realty.route("/<int:realty_id>")
class RealtyItem(Resource):
    @ns_realty.marshal_with(realty_model)
    def get(self, realty_id):
        DBSession = get_session()
        try:
            realty = RealtyService(DBSession).get_realty(realty_id)
            return realty, 200
        except Exception:
            ns_realty.abort(404, f"Realty with id={realty_id} not found")
        finally:
            DBSession.close()

    @jwt_required()
    @role_required(['realtor', 'admin'])
    @ns_realty.expect(realty_model)
    @ns_realty.doc(responses={200: "Updated"})
    # !! doesn't work as expected !! Lost realty model fields that came epmty !! Use patch instead
    def put(self, realty_id):
        DBSession = get_session()
        user_id = request.user["user_id"]
        #request.json["user_id"] = user_id
        realty = Realty.model_validate(request.json)
        # Owner check against the database, not against user_id sent in the body.
        try:
            RealtyService(DBSession).get_for_edit(realty_id, request.user)
        except KeyError:
            ns_realty.abort(404, f"Realty with id={realty_id} not found")
        except PermissionError as e:
            ns_realty.abort(403, str(e))
        if realty.user_id != user_id:
            ns_realty.abort(403, "You are not authorized to modify this realty listing.")

        #try:
        RealtyService(DBSession).replace_realty(realty, realty_id)
        return {"message": "Updated"}, 200
        #except Exception as ex:
            #ns_realty.abort(404, f"Realty with id={realty_id} not found. Ex: {ex}")
            #raise ex

    @jwt_required()
    @role_required(['realtor', 'admin'])
    @ns_realty.doc(responses={200: "Updated"})
    def patch(self, realty_id):
        DBSession = get_session()
        realty = RealtyPatch.model_validate(request.json)
        update_data = realty.model_dump(exclude_unset=True, exclude_none=True)
        # Only the owner edits a listing (admins moderate, they do not edit).
        try:
            RealtyService(DBSession).get_for_edit(realty_id, request.user)
        except KeyError:
            ns_realty.abort(404, f"Realty with id={realty_id} not found")
        except PermissionError as e:
            ns_realty.abort(403, str(e))
        # Status changes go through /status (owner) and /api/admin (moderation).
        if {"status", "published_at", "is_deleted"} & update_data.keys():
            ns_realty.abort(403, "Use PATCH /api/realty/<id>/status to change the status.")
        RealtyService(DBSession).patch_realty(realty, realty_id)
        return {"message": "Updated"}, 200

    @jwt_required()
    @role_required(['realtor', 'admin'])
    def delete(self, realty_id):
        # The owner, or an admin as moderation. Before, the permission was calculated
        # but not enforced, so any realtor could delete any listing.
        DBSession = get_session()
        try:
            RealtyService(DBSession).delete_realty_as(realty_id, request.user)
            return {'message': f'Realty {realty_id} deleted'}, 200
        except KeyError:
            return {'message': f'Realty {realty_id} not found'}, 404
        except PermissionError as e:
            return {'message': str(e)}, 403



@ns_realty.route("/<int:realty_id>/publish")
class RealtyPublish(Resource):
    @jwt_required()
    @role_required(['admin'])
    def patch(self, realty_id):
        # Same action as PATCH /api/admin/realties/<id>/publish (kept for existing clients).
        DBsession = get_session()
        try:
            RealtyService(DBsession).publish_realty(realty_id)
            return {"message": "Published"}, 200
        except KeyError:
            ns_realty.abort(404, f"Realty with id={realty_id} not found")
        except StatusChangeError as e:
            ns_realty.abort(409, str(e))
        finally:
            DBsession.close()


@ns_realty.route("/<int:realty_id>/status")
class RealtyStatus(Resource):
    @jwt_required()
    @role_required(['realtor', 'admin'])
    @ns_realty.doc(description='Body: {"status": "on_hold" | "sold" | "withdrawn" | "active" | "pending"}. '
                               '"pending" relists a withdrawn or expired listing for moderation.')
    def patch(self, realty_id):
        target = (request.json or {}).get("status")
        DBsession = get_session()
        try:
            RealtyService(DBsession).change_status(realty_id, target, request.user)
            return {"message": "Status updated"}, 200
        except KeyError:
            return {"message": f"Realty with id={realty_id} not found"}, 404
        except PermissionError as e:
            return {"message": str(e)}, 403
        except StatusChangeError as e:
            return {"message": str(e)}, 409
        finally:
            DBsession.close()


@ns_realty.route("/my")
class RealtyCreatorList(Resource):
    @jwt_required()
    @role_required(['realtor', 'admin'])
    @ns_realty.marshal_list_with(realty_model)
    def get(self):
        DBSession = get_session()
        user = request.user
        user_id = user["user_id"]

        status = request.args.get('status')
        is_deleted = request.args.get('is_deleted')

        # Логика такая, что мы передаем в метод id пользователя и фильтруем сразу по этому id
        realties = RealtyService(DBSession).get_my_realties(user_id, status=status, is_deleted=is_deleted)
        print(realties)
        return realties, 200

@ns_realty.route("/my/<int:realty_id>")
class RealtyCreatorList(Resource):
    @jwt_required()
    @role_required(['realtor', 'admin'])
    @ns_realty.marshal_list_with(realty_model)
    def get(self, realty_id):
        DBSession = get_session()
        user = request.user
        user_id = user["user_id"]
        user_role = user["role"]

        # Логика такая, что мы передаем в метод id пользователя и фильтруем сразу по этому id
        realty = RealtyService(DBSession).get_active_realty(user_id, realty_id)
        print(realty)
        return realty, 200
