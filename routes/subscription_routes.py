from flask import Blueprint, jsonify, request

from services.subscription_service import (
    get_subscription,
    cancel_subscription,
    mute_site_for_subscription,
)


subscription_bp = Blueprint("subscriptions", __name__)


@subscription_bp.get("/<int:subscription_id>")
def subscription_details(subscription_id):
    result = get_subscription(subscription_id)

    if not result["success"]:
        return jsonify(result), 404

    return jsonify({
        "success": True,
        "subscription": result["subscription"].to_dict()
    })


@subscription_bp.post("/<int:subscription_id>/cancel")
def cancel(subscription_id):
    result = cancel_subscription(subscription_id)

    if not result["success"]:
        return jsonify(result), 404

    return jsonify({
        "success": True,
        "subscription": result["subscription"].to_dict()
    })


@subscription_bp.post("/<int:subscription_id>/mute-site")
def mute_site(subscription_id):
    data = request.get_json(silent=True) or {}
    site_id = data.get("site_id", "").strip()

    result = mute_site_for_subscription(subscription_id, site_id)

    if not result["success"]:
        return jsonify(result), 400

    return jsonify({
        "success": True,
        "message": "Future alerts for this site are now muted.",
        "subscription": result["subscription"].to_dict()
    })