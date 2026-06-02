from flask import Blueprint, jsonify, request

from bankid.bankid_service import (
    get_verified_personal_number_digest,
    is_bankid_verified,
)
from services.subscription_service import (
    account_subscription_to_dict,
    add_visited_site,
    cancel_subscription,
    delete_subscription_account,
    get_subscription_for_identity,
    set_site_notification_preference,
    update_subscription_account,
)


subscription_bp = Blueprint("subscriptions", __name__)


def authenticated_subscription(subscription_id):
    if not is_bankid_verified():
        return None, (
            jsonify({
                "success": False,
                "requires_bankid": True,
                "error": "Complete BankID authentication to manage this account.",
            }),
            401,
        )

    result = get_subscription_for_identity(
        subscription_id,
        get_verified_personal_number_digest(),
    )

    if not result["success"]:
        status_code = 404 if result["error"] == "Subscription not found" else 403
        return None, (jsonify(result), status_code)

    return result["subscription"], None


@subscription_bp.get("/<int:subscription_id>")
def subscription_details(subscription_id):
    subscription, error_response = authenticated_subscription(subscription_id)

    if error_response:
        return error_response

    return jsonify({
        "success": True,
        "subscription": account_subscription_to_dict(subscription),
    })


@subscription_bp.patch("/<int:subscription_id>")
def update_account(subscription_id):
    subscription, error_response = authenticated_subscription(subscription_id)

    if error_response:
        return error_response

    data = request.get_json(silent=True) or {}

    if not any(key in data for key in ["display_name", "email", "phone"]):
        return jsonify({
            "success": False,
            "error": "Send at least one account field to update.",
        }), 400

    result = update_subscription_account(
        subscription,
        display_name=data.get("display_name") if "display_name" in data else None,
        email=data.get("email") if "email" in data else None,
        phone=data.get("phone") if "phone" in data else None,
    )

    if not result["success"]:
        return jsonify(result), 400

    return jsonify({
        "success": True,
        "subscription": account_subscription_to_dict(subscription),
    })


@subscription_bp.delete("/<int:subscription_id>")
def delete_account(subscription_id):
    subscription, error_response = authenticated_subscription(subscription_id)

    if error_response:
        return error_response

    return jsonify(delete_subscription_account(subscription))


@subscription_bp.post("/<int:subscription_id>/cancel")
def cancel(subscription_id):
    subscription, error_response = authenticated_subscription(subscription_id)

    if error_response:
        return error_response

    result = cancel_subscription(subscription_id)

    if not result["success"]:
        return jsonify(result), 404

    return jsonify({
        "success": True,
        "subscription": result["subscription"].to_dict()
    })


@subscription_bp.post("/<int:subscription_id>/mute-site")
def mute_site(subscription_id):
    subscription, error_response = authenticated_subscription(subscription_id)

    if error_response:
        return error_response

    data = request.get_json(silent=True) or {}
    site_id = data.get("site_id", "").strip()

    result = set_site_notification_preference(subscription, site_id, muted=True)

    if not result["success"]:
        return jsonify(result), 400

    return jsonify({
        "success": True,
        "message": "Future alerts for this site are now muted.",
        "subscription": account_subscription_to_dict(subscription),
    })


@subscription_bp.patch("/<int:subscription_id>/notification-sites/<path:site_id>")
def update_site_notifications(subscription_id, site_id):
    subscription, error_response = authenticated_subscription(subscription_id)

    if error_response:
        return error_response

    data = request.get_json(silent=True) or {}

    if "muted" not in data or not isinstance(data["muted"], bool):
        return jsonify({
            "success": False,
            "error": "muted must be true or false",
        }), 400

    result = set_site_notification_preference(subscription, site_id, data["muted"])

    if not result["success"]:
        return jsonify(result), 400

    return jsonify({
        "success": True,
        "subscription": account_subscription_to_dict(subscription),
    })


@subscription_bp.post("/<int:subscription_id>/visited-sites")
def add_account_visited_site(subscription_id):
    subscription, error_response = authenticated_subscription(subscription_id)

    if error_response:
        return error_response

    data = request.get_json(silent=True) or {}
    result = add_visited_site(
        subscription,
        site_id=data.get("site_id"),
        mute_notifications=bool(data.get("mute_notifications", False)),
    )

    if not result["success"]:
        return jsonify(result), 400

    return jsonify({
        "success": True,
        "subscription": account_subscription_to_dict(subscription),
    })
