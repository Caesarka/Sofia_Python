from sqlalchemy.exc import IntegrityError
from flask_restx import Resource
from flask import jsonify, redirect, request, make_response
from L4_Data_Access import db_sql
from L4_Data_Access.orm.session import get_session
from L3_Business_Logic.user_service import UserService
from L2_Api_Controllers.schemas.user_model import UserAuth, UserCreate, UserLogin, UserPublic, UserUpdate
from L2_Api_Controllers.user_api_model import ns_user, user_model, auth_model, update_model
from .auth.utils import create_access_token
from .auth.jwt_utils import jwt_required
from pydantic import ValidationError

@ns_user.route("/register")
class Register(Resource):
    @ns_user.expect(user_model)
    def post(self):
        DBSession = get_session()
        if request.is_json:
            try:
                user_data = request.json
                if not user_data:
                    return {"message": "Missing JSON body"}, 400
                try:
                    user_create = UserService(DBSession).register_user(user_data)
                
                except IntegrityError as e:
                    print("IntegrityError:", e)
                    return {"message": "User with this email already exists"}, 405

                except ValidationError as e:
                    return {"message": "Invalid input", "errors": e.errors()}, 422

                # Never send the password hash back to the client.
                user_create.pop("password", None)
                return user_create, 201
        
            except Exception as e:
                print("Unexpected error in registration:", e)
                return {"message": "Internal server error"}, 500
            finally:
                DBSession.close()

        else:
            try:
                form_data = request.form
                user_data = {
                    "name": form_data.get("username"),
                    "email": form_data.get("email"),
                    "password": form_data.get("password"),
                    "role": form_data.get("role")
                }
                if not all(user_data.values()):
                    return {"message": "Missing form fields"}, 400
                try:
                    user_create = UserService(DBSession).register_user(user_data)
                
                except IntegrityError as e:
                    print("IntegrityError:", e)
                    return {"message": "User with this email already exists"}, 405

                except ValidationError as e:
                    return {"message": "Invalid input", "errors": e.errors()}, 422

                return redirect('/ssr/login')
        
            except Exception as e:
                print("Unexpected error in registration:", e)
                return {"message": "Internal server error"}, 500
            finally:
                DBSession.close()



@ns_user.route("/")
class UserList(Resource):
    @ns_user.expect(user_model)
    def get(self):
        DBSession = get_session()
        users = UserService(DBSession).get_all_users()
        return users, 200


@ns_user.route("/login")
class Login(Resource):
    @ns_user.expect(auth_model)
    def post(self):
        DBSession = get_session()

        if request.is_json:
            data = request.json
        else:
            data = request.form.to_dict()

        try:
            user_request = UserLogin.model_validate(data)
        except ValidationError as e:
            if request.is_json:
                return make_response({"message": "Invalid input", "errors": e.errors()}, 422)
            # HTML form (SSR): go back to the login page instead of showing raw JSON
            return redirect('/ssr/login?error=missing')

        print("Login attempt for:", user_request.email)

        user_service = UserService(DBSession)
        user = user_service.get_user_by_email(user_request.email)
        is_valid, upgraded_hash = (False, None)
        if user:
            is_valid, upgraded_hash = UserAuth.verify_password(user_request.password, user.password)
        if not is_valid:
            if request.is_json:
                return make_response({"message": "Invalid credentials"}, 401)
            return redirect('/ssr/login?error=invalid')

        if user.status != 'active':
            # Blocked by an admin (or a deleted account): correct password, but no access.
            if request.is_json:
                return make_response({"message": "Account is blocked"}, 403)
            return redirect('/ssr/login?error=blocked')

        if upgraded_hash:
            # Old unsalted SHA-256 hash: replace it now that we know the password.
            user_service.update_password_hash(user.id, upgraded_hash)


        access_token = create_access_token({
            "user_id": user.id, 
            "user_name": user.name, 
            "role": user.role
        })

        if request.is_json:
            response = make_response({"message": f"Welcome {user.name}"}, 200)
        else:
            response = redirect('/ssr/profile')

        response.set_cookie(
            "access_token",
            access_token,
            httponly=True,
            samesite="Strict",
            max_age=60*60*24
        )
        return response



        

@ns_user.route("/logout")
class Logout(Resource):
    @jwt_required()
    def post(self):
        resp = make_response(jsonify({"message": "Logged out successfully"}, 200))
        resp.set_cookie("access_token", "", expires=0, httponly=True, samesite="Strict")
        return resp
    

@ns_user.route("/<int:user_id>")
class UserDetail(Resource):
    @jwt_required()
    @ns_user.doc(responses={200: "No content"})
    def get(self, user_id):
        DBSession = get_session()
        user_id = request.user["user_id"]
        user = UserService(DBSession).get_user_by_id(user_id)
        if not user:
            return {"error": f"User with id={user_id} not found"}, 404
        return UserPublic.model_validate(user).model_dump(), 200

    @jwt_required()
    @ns_user.doc(responses={200: "No content"})
    @ns_user.marshal_with(update_model)
    def put(self, user_id):
        try:
            DBSession = get_session()
            user_id = request.user["user_id"]
        except Exception as e:
            ns_user.abort(401, f'Invalid or missing token: {e}')

        json_data = request.json
        if not json_data:
            ns_user.abort(400, "Missing JSON body")
        try:
            update_data = UserUpdate.model_validate(json_data, strict=False)
        except ValidationError as e:
            ns_user.abort(422, f'Invalid data: {e.errors}')
        
        if update_data.password:
            update_data.password = UserAuth.hash_password(update_data.password)
        
        try:
            UserService(DBSession).update_user(update_data, user_id)
        except ValueError as e:
            ns_user.abort(409, f'Conflict data: {e}')
        except KeyError as e:
            ns_user.abort(404, f'User not found')
        except Exception as e:
            ns_user.abort(500, f'An unexcpected error occured! {e}')

        return {"message": "Profile updated"}, 200

#    @jwt_required()
#    @ns_user.doc()
#    def delete(self, user_id):
#        try:
#            is_deleted = db_sql.delete_user_orm(user_id)
#            if is_deleted:
#                return {'message': f'User with id {user_id} deleted'}, 200
#            else:
#                return {'message': f'User with id {user_id} not found'}, 403
#        except Exception as e:
#            return {'message': str(e)}, 500
#        


@ns_user.route("/profile")
class UserProfile(Resource):
    @jwt_required()
    def get(self):
        DBSession = get_session()
        user_id = request.user["user_id"]
        user = UserService(DBSession).get_user_by_id(user_id)
        if not user:
            return {"error": f"User with id={user_id} not found"}, 404
        return UserPublic.model_validate(user).model_dump(), 200

    @jwt_required()
    @ns_user.expect(update_model)
    @ns_user.doc(responses={200: "Updated"})
    def put(self):
        try:
            DBSession = get_session()
            user_id = request.user["user_id"]
        except Exception as e:
            ns_user.abort(401, f'Invalid or missing token: {e}')

        json_data = request.json
        if not json_data:
            ns_user.abort(400, "Missing JSON body")
        try:
            update_data = UserUpdate.model_validate(json_data, strict=False)
        except ValidationError as e:
            ns_user.abort(422, f'Invalid data: {e.errors}')
        
        if update_data.password:
            update_data.password = UserAuth.hash_password(update_data.password)
        
        try:
            UserService(DBSession).update_user(update_data, user_id)
        except ValueError as e:
            ns_user.abort(409, f'Conflict data: {e}')
        except KeyError as e:
            ns_user.abort(404, f'User not found')
        except Exception as e:
            ns_user.abort(500, f'An unexcpected error occured! {e}')

        return {"message": "Profile updated"}, 200
    
    @jwt_required()
    @ns_user.doc()
    def delete(self):
        DBSession = get_session()
        user_id = request.user["user_id"]
        is_deleted = UserService(DBSession).delete_user(user_id)

        if is_deleted:
            return {'message': f'User with id {user_id} deleted'}, 200
        else:
            return {'message': f'User with id {user_id} not found'}, 404
