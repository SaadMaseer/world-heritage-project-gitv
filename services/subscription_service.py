from datetime import datetime, timezone

from models.database import db, Subscription


def normalize_email(email):
    email = (email or "").strip().lower()

    if not email:
        return {
            "success": False,
            "error": "Email is required"
        }

    if "@" not in email or "." not in email:
        return {
            "success": False,
            "error": "Email address is invalid"
        }

    return {
        "success": True,
        "email": email
    }


def normalize_phone(phone):
    phone = (phone or "").strip()
    phone = phone.replace(" ", "").replace("-", "")

    if not phone:
        return {
            "success": False,
            "error": "Phone number is required"
        }

    if not phone.startswith("+"):
        return {
            "success": False,
            "error": "Phone number must use international format, for example +46701234567"
        }

    digits = phone[1:]

    if not digits.isdigit() or len(digits) < 8 or len(digits) > 15:
        return {
            "success": False,
            "error": "Phone number is invalid"
        }

    return {
        "success": True,
        "phone": phone
    }


def normalize_subscription_contact(email, phone):
    email_result = normalize_email(email)

    if not email_result["success"]:
        return email_result

    phone_result = normalize_phone(phone)

    if not phone_result["success"]:
        return phone_result

    return {
        "success": True,
        "email": email_result["email"],
        "phone": phone_result["phone"]
    }


def create_pending_subscription(email, phone, selected_site_id=None):
    normalized = normalize_subscription_contact(email, phone)

    if not normalized["success"]:
        return normalized

    subscription = Subscription(
        email=normalized["email"],
        phone=normalized["phone"],
        active=False,
        stripe_payment_status="pending",
        selected_site_id=selected_site_id,
    )

    db.session.add(subscription)
    db.session.commit()

    return {
        "success": True,
        "subscription": subscription
    }


def stripe_session_value(session, key, default=None):
    if session is None:
        return default

    if isinstance(session, dict):
        return session.get(key, default)

    try:
        return session[key]
    except (KeyError, TypeError):
        pass

    try:
        return getattr(session, key)
    except AttributeError:
        return default


def activate_subscription_from_payment_intent(payment_intent):
    payment_intent_id = stripe_session_value(payment_intent, "id")
    payment_status = stripe_session_value(payment_intent, "status")
    customer_id = stripe_session_value(payment_intent, "customer")
    metadata = stripe_session_value(payment_intent, "metadata", {}) or {}
    subscription_id = stripe_session_value(metadata, "subscription_id")

    if not payment_intent_id:
        return {
            "success": False,
            "error": "Stripe PaymentIntent id is missing"
        }

    subscription = None

    if subscription_id:
        subscription = db.session.get(Subscription, subscription_id)

    if not subscription:
        subscription = Subscription.query.filter_by(
            stripe_payment_intent_id=payment_intent_id
        ).first()

    if not subscription:
        return {
            "success": False,
            "error": "Subscription for this Stripe PaymentIntent was not found"
        }

    subscription.stripe_payment_intent_id = payment_intent_id
    subscription.stripe_payment_status = payment_status
    subscription.stripe_customer_id = customer_id

    if payment_status == "succeeded":
        subscription.active = True
        subscription.cancelled_at = None

    db.session.commit()

    return {
        "success": True,
        "subscription": subscription
    }


def get_subscription(subscription_id):
    subscription = Subscription.query.get(subscription_id)

    if not subscription:
        return {
            "success": False,
            "error": "Subscription not found"
        }

    return {
        "success": True,
        "subscription": subscription
    }


def cancel_subscription(subscription_id):
    subscription = Subscription.query.get(subscription_id)

    if not subscription:
        return {
            "success": False,
            "error": "Subscription not found"
        }

    subscription.active = False
    subscription.cancelled_at = datetime.now(timezone.utc)

    db.session.commit()

    return {
        "success": True,
        "subscription": subscription
    }


def mute_site_for_subscription(subscription_id, site_id):
    subscription = Subscription.query.get(subscription_id)

    if not subscription:
        return {
            "success": False,
            "error": "Subscription not found"
        }

    site_id = (site_id or "").strip()

    if not site_id:
        return {
            "success": False,
            "error": "site_id is required"
        }

    muted_sites = set(subscription.muted_site_ids.split(",")) if subscription.muted_site_ids else set()
    muted_sites.discard("")
    muted_sites.add(site_id)

    subscription.muted_site_ids = ",".join(sorted(muted_sites))
    db.session.commit()

    return {
        "success": True,
        "subscription": subscription
    }
