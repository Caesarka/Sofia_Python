from flask_restx import Namespace, fields

ns_realty = Namespace("realty", description="Real Estate")

realty_model = ns_realty.model("Realty", {
    "id":   fields.Integer(readonly=True, description="ID"),
    "title": fields.String(required=True, description="Name"),
    "price": fields.Integer(required=True, description="Price"),
    "city":  fields.String(required=True, description="City"),
    "address":  fields.String(required=True, description="Address"),
    "image": fields.String(required=False),
    "status": fields.String(readonly=True, description="Stored status: inactive (pending review), active, on_hold, sold, withdrawn"),
    "effective_status": fields.String(readonly=True, description="pending, active, on_hold, sold, withdrawn or expired (calculated)"),
    "status_label": fields.String(readonly=True, description="Human-readable status"),
    "actions": fields.List(fields.String, readonly=True, description="Status changes the owner may make"),
    "published_at": fields.DateTime(readonly=True, dt_format="iso8601"),
    "expires_at": fields.DateTime(readonly=True, dt_format="iso8601"),
    "is_deleted": fields.Integer(readonly=True, description="is_deleted"),
    "user_id": fields.Integer(required=False, description="User ID"),
})