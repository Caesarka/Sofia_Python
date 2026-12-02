from flask import Flask, redirect, render_template, g, request, send_from_directory, session
from flask import make_response
from flask_restx import Api

from L2_Api_Controllers.auth.jwt_utils import jwt_required
from L2_Api_Controllers.realty_api_model import ns_realty
from L2_Api_Controllers.schemas.realty_model import RealtyPatch
from L2_Api_Controllers.user_api_model import ns_user
from L2_Api_Controllers import user_controller, realty_controller
from L2_Api_Controllers.admin_controller import ns_admin
from L3_Business_Logic.admin_service import AdminService
from L3_Business_Logic import listing_status

from L3_Business_Logic.user_service import UserService

from L4_Data_Access.sql.session import init_db_if_needed_v1
from L4_Data_Access.orm.session import session_factory, init_db_if_needed_v2, get_session, close_request_sessions
#from api.user import Register, UserList, Login
init_db_if_needed_v1()
init_db_if_needed_v2()

app = Flask(__name__, template_folder='L1_Html_Client/views', static_folder='L1_Html_Client/assets', static_url_path='/assets')
app.secret_key = "supersecret"
app.teardown_appcontext(close_request_sessions)
# Button texts for listing status actions, available in every Jinja template.
app.jinja_env.globals["ACTION_LABELS"] = listing_status.ACTION_LABELS

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/ssr')
@jwt_required(optional=True)
def ssr():
    return redirect('/ssr/realties')

@app.route('/ssr/realties')
@jwt_required(optional=True)
def ssr_realties():
    DBSession = get_session()
    try:
        realties = realty_controller.RealtyService(DBSession).get_all_active_realties()
        favorite_ids = set()

        if request.user and request.user.get("role") == "buyer":
            favorites = realty_controller.RealtyService(DBSession).get_saved_realties(
                request.user["user_id"]
            )
            favorite_ids = {realty.id for realty in favorites}

        return render_template(
            'pages/realties.html',
            realties=realties,
            favorite_ids=favorite_ids,
        )
    finally:
        DBSession.close()

# Error codes the login API puts into the redirect URL -> text shown on the page.
LOGIN_ERRORS = {
    "invalid": "Incorrect email or password. Please try again.",
    "missing": "Please enter your email and password.",
    "blocked": "This account is blocked. Please contact the administrator.",
}

@app.route('/ssr/login')
@jwt_required(optional=True)
def ssr_login():
    error = LOGIN_ERRORS.get(request.args.get("error"))
    return render_template('pages/login.html', user=request.user, error=error)

@app.route('/ssr/register')
@jwt_required(optional=True)
def ssr_register():
    return render_template('pages/register.html')

@app.route('/ssr/about')
@jwt_required(optional=True)
def ssr_about():
    return render_template('pages/about.html')

@app.route('/ssr/profile')
@jwt_required()
def ssr_profile():
    if not request.user:
        return redirect('/ssr/login')
    
    DBSession = get_session()
    try:
        user_id = request.user["user_id"]
        user = UserService(DBSession).get_user_by_id(user_id)

        if request.user.get("role") in ["realtor", "admin"]:
            realties = realty_controller.RealtyService(DBSession).get_my_realties(
                user_id,
                is_deleted=False,
            )
            return render_template(
                'pages/profile.html',
                user=user,
                realties=realties,
                favorites=[],
                favorite_ids=set()
            )
        
        elif request.user.get("role") == "buyer":
            favorites = realty_controller.RealtyService(DBSession).get_saved_realties(
                user_id
            )
            favorite_ids = {realty.id for realty in favorites}
            return render_template(
                'pages/profile.html',
                user=user,
                realties=[],
                favorites=favorites,
                favorite_ids=favorite_ids
            )
        else:
            return {"message": "Unsupported role"}, 403
    finally:
        DBSession.close()

@app.route('/ssr/logout', methods=['POST'])
@jwt_required(optional=True)
def ssr_logout():
    response = make_response(redirect('/ssr'))
    response.set_cookie("access_token", "", expires=0, httponly=True, samesite="Strict")
    return response

# ---- Admin panel (SSR) ----

def _admin_redirect():
    """None if the current user is an admin, otherwise where to send them."""
    if not request.user:
        return redirect('/ssr/login')
    if request.user.get("role") != "admin":
        return redirect('/ssr/realties')
    return None

@app.route('/ssr/admin')
@jwt_required(optional=True)
def ssr_admin():
    not_allowed = _admin_redirect()
    if not_allowed:
        return not_allowed

    tab = request.args.get("tab", "listings")
    status = request.args.get("status", "pending")
    query = request.args.get("q", "").strip()
    DBSession = get_session()
    try:
        service = AdminService(DBSession)
        pending_count = service.count_pending()
        listings = service.list_realties(status or None) if tab == "listings" else []
        users = service.list_users(query) if tab == "users" else []
        return render_template(
            'pages/admin.html',
            tab=tab, status=status, query=query,
            listings=listings, users=users, pending_count=pending_count,
            error=request.args.get("error"),
        )
    except ValueError:
        return redirect('/ssr/admin')
    finally:
        DBSession.close()

@app.route('/ssr/admin/realty/<int:id>/<action>', methods=['POST'])
@jwt_required(optional=True)
def ssr_admin_moderate(id, action):
    not_allowed = _admin_redirect()
    if not_allowed:
        return not_allowed
    back = request.referrer or '/ssr/admin'
    DBSession = get_session()
    try:
        AdminService(DBSession).apply_action(id, action, request.user)
        return redirect(back)
    except KeyError:
        return redirect('/ssr/admin?error=Listing+not+found')
    except ValueError as e:  # includes StatusChangeError
        return redirect(f'/ssr/admin?error={e}')
    finally:
        DBSession.close()

@app.route('/ssr/realty/<int:id>/status', methods=['POST'])
@jwt_required()
def ssr_change_realty_status(id):
    """The realtor who owns the listing changes its status from the profile page."""
    if not request.user:
        return redirect('/ssr/login')
    DBSession = get_session()
    try:
        realty_controller.RealtyService(DBSession).change_status(id, request.form.get("status"), request.user)
        return redirect(request.referrer or '/ssr/profile')
    except KeyError:
        return "Listing not found", 404
    except PermissionError as e:
        return str(e), 403
    except ValueError as e:  # StatusChangeError
        return str(e), 409
    finally:
        DBSession.close()

@app.route('/ssr/admin/user/<int:id>/<action>', methods=['POST'])
@jwt_required(optional=True)
def ssr_admin_user(id, action):
    not_allowed = _admin_redirect()
    if not_allowed:
        return not_allowed
    if action not in ("block", "unblock"):
        return {"message": "Unknown action"}, 400
    back = request.referrer or '/ssr/admin?tab=users'
    DBSession = get_session()
    try:
        AdminService(DBSession).set_user_blocked(request.user["user_id"], id, action == "block")
        return redirect(back)
    except ValueError as e:
        return redirect(f'/ssr/admin?tab=users&error={e}')
    except KeyError:
        return redirect('/ssr/admin?tab=users&error=User+not+found')
    finally:
        DBSession.close()

@app.route('/ssr/realty/create', methods=['GET', 'POST'])
@jwt_required()
def ssr_create_realty_page():
    if request.user.get("role") not in ["realtor", "admin"]:
        return redirect('/ssr/profile')

    if request.method == 'GET':
        return render_template('pages/create_realty.html')

    DBSession = get_session()
    try:
        realty_data = {
            "title": request.form.get("title"),
            "price": request.form.get("price"),
            "city": request.form.get("city"),
            "address": request.form.get("address"),
            "image": request.form.get("image") or "/assets/default.jpg",
            "user_id": request.user["user_id"],
        }
        realty_controller.RealtyService(DBSession).create_realty(realty_data)
        return redirect('/ssr/profile')
    finally:
        DBSession.close()

@app.route('/ssr/realty/<int:id>/edit', methods=['GET', 'POST'])
@jwt_required()
def ssr_patch_realty(id):
    if request.user.get("role") not in ["realtor", "admin"]:
        return redirect('/ssr/profile')
    
    DBSession = get_session()
    try:
        realty_service = realty_controller.RealtyService(DBSession)
        try:
            # Only the owner edits; admins moderate but do not edit listings.
            realty = realty_service.get_for_edit(id, request.user)
        except (KeyError, PermissionError):
            return redirect('/ssr/profile')

        if request.method == 'GET':
            return render_template('pages/edit_realty.html', realty=realty)
        
        patch_data = RealtyPatch(
            title=request.form.get("title"),
            price=request.form.get("price"),
            city=request.form.get("city"),
            address=request.form.get("address"),
            image=request.form.get("image") or "/assets/default.jpg",
        )
        realty_service.patch_realty(patch_data, id)
        return redirect('/ssr/profile')
    finally:
        DBSession.close()


@app.route('/ssr/realty/<int:id>/delete', methods=['POST', 'DELETE'])
@jwt_required()
def ssr_delete_realty(id):
    if request.user.get("role") not in ["realtor", "admin"]:
        return redirect('/ssr/profile')
    
    DBSession = get_session()
    try:
        try:
            # The owner, or an admin (moderation).
            realty_controller.RealtyService(DBSession).delete_realty_as(id, request.user)
        except (KeyError, PermissionError):
            return redirect('/ssr/profile')
        # Back to where the button was pressed (profile, listings or the admin panel).
        return redirect(request.referrer or '/ssr/profile')
    finally:
        DBSession.close()

@app.route('/ssr/realty/<int:id>/follow', methods=['POST'])
@jwt_required()
def ssr_follow_realty(id):
    if request.user.get('role') != 'buyer':
        return redirect('/ssr/profile')
    
    DBSession = get_session()
    try:
        user_id = request.user["user_id"]
        realty_service = realty_controller.RealtyService(DBSession)
        realty = realty_service.get_realty(id)
        if not realty:
            return redirect('/ssr/realties')

        realty_service.follow_realty(user_id, id)
        return redirect('/ssr/realties')
       
    except  ValueError as e:
        return f"Error: {e}", 400
    finally:
        DBSession.close()
        
@app.route('/ssr/realty/<int:id>/unfollow', methods=['POST'])
@jwt_required()
def ssr_unfollow_realty(id):
    if request.user.get('role') != 'buyer':
        return redirect('/ssr/profile')
    
    DBSession = get_session()
    try:
        user_id = request.user["user_id"]
        realty_service = realty_controller.RealtyService(DBSession)
        realty = realty_service.get_realty(id)
        if not realty:
            return redirect('/ssr/realties')

        realty_service.unfollow_realty(user_id, id)
        return redirect('/ssr/profile')
       
    except  ValueError as e:
        return f"Error: {e}", 400
    finally:
        DBSession.close()
        


api = Api(app, title="My API", doc="/doc/")
api.add_namespace(ns_realty, path='/api/realty')
api.add_namespace(ns_user, path='/api/user')
api.add_namespace(ns_admin, path='/api/admin')


#@app.before_request
#def create_session_db():
#    get_session()
    
#@app.teardown_request
#def teardown_db(exception=None):
#    close_db_session(exception)

# The fallback route
@app.route("/csr", defaults={"path": ""})
@app.route("/csr/<path:path>")
def csrFallback(path):
    # Log the path or handle it as needed
    print(f"Fallback route triggered for path: {path}")
    # For a SPA, you might return the index.html file
    return send_from_directory(app.static_folder, "csr.html")

@app.route("/vue", defaults={"path": ""})
@app.route("/vue/<path:path>")
def vue_fallback(path):
    return send_from_directory(app.static_folder, "vue.html")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
