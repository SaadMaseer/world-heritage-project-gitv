from flask import Blueprint, jsonify, request

from services.notification_service import (
    run_proximity_check,
    send_manual_notification,
    get_notification_logs,
    send_direct_notification,
)


# Internal blueprint (prefix /api/notifications): subscription/proximity flow.
notification_bp = Blueprint("notifications", __name__)

# Public, provider-agnostic blueprint (prefix /api/notification): shared
# cross-team contract described in the interoperability spec.
notification_api_bp = Blueprint("notification_api", __name__)

# HTTP status code per standardized error code from the shared spec.
_ERROR_STATUS = {
    "invalid_type": 400,
    "invalid_recipient": 400,
    "invalid_message": 400,
    "cooldown": 429,
    "server_error": 500,
}


@notification_bp.get("/health")
def notification_health():
    return jsonify({
        "success": True,
        "status": "ok",
        "message": "Notification service is running"
    })


@notification_bp.post("/proximity-check")
def proximity_check():
    data = request.get_json(silent=True) or {}

    subscription_id = data.get("subscription_id")
    latitude = data.get("latitude")
    longitude = data.get("longitude")
    channel = data.get("channel", "both")

    if subscription_id is None:
        return jsonify({
            "success": False,
            "error": "subscription_id is required"
        }), 400

    if latitude is None or longitude is None:
        return jsonify({
            "success": False,
            "error": "latitude and longitude are required"
        }), 400

    try:
        subscription_id = int(subscription_id)
        latitude = float(latitude)
        longitude = float(longitude)
    except ValueError:
        return jsonify({
            "success": False,
            "error": "subscription_id, latitude and longitude must be valid numbers"
        }), 400

    result = run_proximity_check(
        subscription_id=subscription_id,
        latitude=latitude,
        longitude=longitude,
        channel=channel,
    )

    status_code = 200 if result.get("success") else 400
    return jsonify(result), status_code


@notification_bp.post("/notify-subscriber")
def notify_subscriber():
    data = request.get_json(silent=True) or {}

    subscription_id = data.get("subscription_id")
    site_id = data.get("site_id")
    channel = data.get("channel", "both")
    force = bool(data.get("force", False))

    if subscription_id is None:
        return jsonify({
            "success": False,
            "error": "subscription_id is required"
        }), 400

    if not site_id:
        return jsonify({
            "success": False,
            "error": "site_id is required"
        }), 400

    try:
        subscription_id = int(subscription_id)
    except ValueError:
        return jsonify({
            "success": False,
            "error": "subscription_id must be a valid number"
        }), 400

    result = send_manual_notification(
        subscription_id=subscription_id,
        site_id=site_id,
        channel=channel,
        force=force,
    )

    status_code = 200 if result.get("success") else 400
    return jsonify(result), status_code


@notification_bp.get("/logs/<int:subscription_id>")
def logs(subscription_id):
    return jsonify({
        "success": True,
        "subscription_id": subscription_id,
        "logs": get_notification_logs(subscription_id)
    })


@notification_api_bp.post("/send")
def send_notification():
    """
    Shared, provider-agnostic notification endpoint (see interoperability spec).

    Request:  {channel, to, message, subject?, user_id?, site_id?}
    Success:  {"success": true, "channel": "<sms|email>"}            (200)
    Error:    {"success": false, "error": "<standardized code>"}     (400/429/500)
    """

    data = request.get_json(silent=True) or {}

    result = send_direct_notification(
        channel=data.get("channel"),
        to=data.get("to"),
        message=data.get("message"),
        subject=data.get("subject"),
        user_id=data.get("user_id"),
        site_id=data.get("site_id"),
    )

    if result.get("ok"):
        return jsonify({"success": True, "channel": result["channel"]}), 200

    error = result["error"]
    return jsonify({"success": False, "error": error}), _ERROR_STATUS.get(error, 400)
