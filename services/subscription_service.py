from datetime import datetime, timezone
import hmac

from models.database import db, NotificationLog, Subscription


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


def bind_subscription_to_bankid(subscription, identity_digest):
    if not identity_digest:
        return {
            "success": False,
            "error": "BankID identity could not be read from the active session"
        }

    if (
        subscription.bankid_identity_digest
        and not hmac.compare_digest(subscription.bankid_identity_digest, identity_digest)
    ):
        return {
            "success": False,
            "error": "BankID identity does not match this subscription"
        }

    subscription.bankid_identity_digest = identity_digest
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


def get_subscription_for_identity(subscription_id, identity_digest):
    result = get_subscription(subscription_id)

    if not result["success"]:
        return result

    subscription = result["subscription"]

    if not identity_digest or not subscription.bankid_identity_digest:
        return {
            "success": False,
            "error": "This subscription is not linked to the authenticated BankID identity"
        }

    if not hmac.compare_digest(subscription.bankid_identity_digest, identity_digest):
        return {
            "success": False,
            "error": "BankID identity does not match this subscription"
        }

    return result


def _site_ids(value):
    return {
        site_id.strip()
        for site_id in (value or "").split(",")
        if site_id.strip()
    }


def _serialize_site_ids(site_ids):
    return ",".join(sorted(site_ids))


def _site_summary(site_id):
    from services.site_service import get_site_by_id

    site = get_site_by_id(site_id) or {}
    return {
        "id": str(site_id),
        "name": site.get("name") or str(site_id),
        "country": site.get("country") or "",
    }


def account_subscription_to_dict(subscription):
    data = subscription.to_dict()
    visited_site_ids = _site_ids(subscription.visited_site_ids)
    muted_site_ids = _site_ids(subscription.muted_site_ids)
    notification_site_ids = visited_site_ids | muted_site_ids

    if subscription.selected_site_id:
        notification_site_ids.add(subscription.selected_site_id)

    data["visited_sites"] = [
        _site_summary(site_id)
        for site_id in sorted(visited_site_ids)
    ]
    data["notification_sites"] = [
        {
            **_site_summary(site_id),
            "muted": site_id in muted_site_ids,
        }
        for site_id in sorted(notification_site_ids)
    ]
    return data


def update_subscription_account(subscription, display_name=None, email=None, phone=None):
    if display_name is not None:
        display_name = str(display_name).strip()

        if len(display_name) > 120:
            return {
                "success": False,
                "error": "Name must contain at most 120 characters"
            }

        subscription.display_name = display_name or None

    if email is not None:
        result = normalize_email(email)

        if not result["success"]:
            return result

        subscription.email = result["email"]

    if phone is not None:
        result = normalize_phone(phone)

        if not result["success"]:
            return result

        subscription.phone = result["phone"]

    db.session.commit()
    return {
        "success": True,
        "subscription": subscription
    }


def set_site_notification_preference(subscription, site_id, muted):
    site_id = str(site_id or "").strip()

    if not site_id:
        return {
            "success": False,
            "error": "site_id is required"
        }

    muted_sites = _site_ids(subscription.muted_site_ids)

    if muted:
        muted_sites.add(site_id)
    else:
        muted_sites.discard(site_id)

    subscription.muted_site_ids = _serialize_site_ids(muted_sites)
    db.session.commit()

    return {
        "success": True,
        "subscription": subscription
    }


def add_visited_site(subscription, site_id, mute_notifications=False):
    site_id = str(site_id or "").strip()

    if not site_id:
        return {
            "success": False,
            "error": "site_id is required"
        }

    visited_sites = _site_ids(subscription.visited_site_ids)
    visited_sites.add(site_id)
    subscription.visited_site_ids = _serialize_site_ids(visited_sites)

    if mute_notifications:
        muted_sites = _site_ids(subscription.muted_site_ids)
        muted_sites.add(site_id)
        subscription.muted_site_ids = _serialize_site_ids(muted_sites)

    db.session.commit()
    return {
        "success": True,
        "subscription": subscription
    }


def delete_subscription_account(subscription):
    NotificationLog.query.filter_by(subscription_id=subscription.id).delete()
    db.session.delete(subscription)
    db.session.commit()

    return {
        "success": True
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

    return set_site_notification_preference(subscription, site_id, muted=True)
