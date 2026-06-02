from flask import Blueprint, jsonify, request, session

from bankid.bankid_service import (
    clear_bankid_verification,
    consume_bankid_verification,
    get_verified_personal_number_digest,
    is_bankid_verified,
)
from models.database import db, Subscription
from services.payment_service import (
    create_payment_intent,
    retrieve_payment_intent,
)
from services.subscription_service import (
    activate_subscription_from_payment_intent,
    bind_subscription_to_bankid,
    create_pending_subscription,
    stripe_session_value,
)


payment_bp = Blueprint("payments", __name__)
PAYMENT_SESSION_KEY = "payment_checkout"


def get_pending_subscription():
    checkout_state = session.get(PAYMENT_SESSION_KEY, {})
    subscription_id = checkout_state.get("subscription_id")

    if not subscription_id:
        return None

    return db.session.get(Subscription, subscription_id)


@payment_bp.post("/checkout")
def checkout():
    data = request.get_json(silent=True) or {}

    legacy_contact_type = data.get("contact_type")

    if legacy_contact_type and legacy_contact_type not in ["email", "phone", "sms"]:
        return jsonify({
            "success": False,
            "error": "contact_type is not supported for this checkout. Send email and phone instead."
        }), 400

    email = data.get("email", "").strip()
    phone = data.get("phone", "").strip()
    site_id = data.get("site_id")

    if not email:
        return jsonify({
            "success": False,
            "error": "Email is required"
        }), 400

    if not phone:
        return jsonify({
            "success": False,
            "error": "Phone number is required"
        }), 400

    result = create_pending_subscription(
        email=email,
        phone=phone,
        selected_site_id=site_id,
    )

    if not result["success"]:
        return jsonify(result), 400

    subscription = result["subscription"]
    session[PAYMENT_SESSION_KEY] = {
        "subscription_id": subscription.id,
    }
    session.modified = True
    clear_bankid_verification()

    return jsonify({
        "success": True,
        "payment_url": "/payment",
        "subscription_id": subscription.id,
    })


@payment_bp.get("/context")
def payment_context():
    subscription = get_pending_subscription()

    if not subscription:
        return jsonify({
            "success": False,
            "error": "No payment is prepared. Start from the subscription form."
        }), 400

    return jsonify({
        "success": True,
        "subscription_id": subscription.id,
        "site_id": subscription.selected_site_id or "",
    })


@payment_bp.post("/payment-intent")
def payment_intent():
    if not is_bankid_verified():
        return jsonify({
            "success": False,
            "error": "Complete BankID authentication before starting Stripe payment."
        }), 403

    subscription = get_pending_subscription()

    if not subscription:
        return jsonify({
            "success": False,
            "error": "No payment is prepared. Start from the subscription form."
        }), 400

    bind_result = bind_subscription_to_bankid(
        subscription,
        get_verified_personal_number_digest(),
    )

    if not bind_result["success"]:
        return jsonify(bind_result), 403

    result = create_payment_intent(subscription)

    if not result["success"]:
        return jsonify(result), 400

    consume_bankid_verification()
    checkout_state = session.get(PAYMENT_SESSION_KEY, {})
    checkout_state["payment_intent_id"] = result["payment_intent_id"]
    session[PAYMENT_SESSION_KEY] = checkout_state
    session.modified = True

    return jsonify(result)


@payment_bp.get("/verify-intent/<payment_intent_id>")
def verify_intent(payment_intent_id):
    stripe_result = retrieve_payment_intent(payment_intent_id)

    if not stripe_result["success"]:
        return jsonify(stripe_result), 400

    payment_intent = stripe_result["payment_intent"]
    activation_result = activate_subscription_from_payment_intent(payment_intent)

    if not activation_result["success"]:
        return jsonify(activation_result), 400

    subscription = activation_result["subscription"]

    return jsonify({
        "success": True,
        "payment_status": stripe_session_value(payment_intent, "status"),
        "site_id": subscription.selected_site_id or "",
        "subscription": subscription.to_dict(),
    })
