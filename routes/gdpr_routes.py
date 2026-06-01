from flask import Blueprint, jsonify, request

from services.purge_service import (
    preview_purge,
    purge_old_cancelled_or_expired_subscriptions,
)


gdpr_bp = Blueprint("gdpr", __name__)


@gdpr_bp.get("/preview")
def preview():
    days_old = request.args.get("days_old", 365)

    try:
        days_old = int(days_old)
    except ValueError:
        return jsonify({
            "success": False,
            "error": "days_old must be a valid number"
        }), 400

    return jsonify(preview_purge(days_old))


@gdpr_bp.post("/purge")
def purge():
    data = request.get_json(silent=True) or {}
    days_old = data.get("days_old", 365)

    try:
        days_old = int(days_old)
    except ValueError:
        return jsonify({
            "success": False,
            "error": "days_old must be a valid number"
        }), 400

    result = purge_old_cancelled_or_expired_subscriptions(days_old)

    return jsonify(result)