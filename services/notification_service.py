from datetime import datetime, timedelta, timezone
import logging
import re
import smtplib
from email.message import EmailMessage

from flask import current_app

from models.database import db, Subscription, NotificationLog
from services.site_service import find_nearest_site

from services.sms_provider import send_sms, mask_phone_number
from services.url_helpers import get_base_url


logger = logging.getLogger(__name__)


def _utc_now():
    return datetime.now(timezone.utc)


def _mask_email(email):
    # keep enough to recognise the recipient in logs without exposing the address.
    if not email or "@" not in email:
        return "****"

    local, _, domain = email.partition("@")
    visible = local[:2] if len(local) > 2 else local[:1]
    return f"{visible}***@{domain}"


def _get_muted_site_ids(subscription):
    if not subscription.muted_site_ids:
        return set()

    return {site_id.strip() for site_id in subscription.muted_site_ids.split(",") if site_id.strip()}


def _build_landing_page_link(site_id, subscription_id):
    domain = get_base_url()
    return f"{domain}/details?site={site_id}&subscription_id={subscription_id}"


def _build_notification_message(site, subscription_id):
    link = _build_landing_page_link(site["id"], subscription_id)

    return (
        f"You are near {site['name']}, a UNESCO World Heritage site. "
        f"Open your dedicated information page here: {link}"
    )


def _recent_notification_exists(subscription_id, site_id):
    cooldown_hours = current_app.config.get("NOTIFICATION_COOLDOWN_HOURS", 24)
    cooldown_start = _utc_now() - timedelta(hours=cooldown_hours)

    recent_log = NotificationLog.query.filter(
        NotificationLog.subscription_id == subscription_id,
        NotificationLog.site_id == str(site_id),
        NotificationLog.status.in_(["sent", "prepared", "test_mode"]),
        NotificationLog.created_at >= cooldown_start,
    ).first()

    return recent_log is not None


def _save_notification_log(subscription_id, site_id, channel, status, message):
    log = NotificationLog(
        subscription_id=subscription_id,
        site_id=str(site_id),
        channel=channel,
        status=status,
        message=message,
    )

    db.session.add(log)
    db.session.commit()

    return log


def _send_console_notification(subscription, channel, message):
    # this is the default reusable development adapter.
    # it proves the notification flow without requiring a real SMS/email provider.
    print("\n--- WORLD HERITAGE NOTIFICATION ---")
    print(f"Subscription ID: {subscription.id}")
    print(f"Channel: {channel}")
    print(f"To email: {subscription.email}")
    print(f"To phone: {subscription.phone}")
    print(f"Message: {message}")
    print("-----------------------------------\n")

    return {
        "success": True,
        "status": "prepared",
        "provider": "console",
    }


DEFAULT_EMAIL_SUBJECT = "You are near a UNESCO World Heritage site"


def _smtp_send(to_email, subject, message):
    smtp_host = current_app.config.get("SMTP_HOST")
    smtp_port = current_app.config.get("SMTP_PORT", 587)
    smtp_username = current_app.config.get("SMTP_USERNAME")
    smtp_password = current_app.config.get("SMTP_PASSWORD")
    from_email = current_app.config.get("SMTP_FROM_EMAIL")

    if not all([smtp_host, smtp_username, smtp_password, from_email]):
        logger.error("SMTP send aborted for %s: SMTP settings are missing", _mask_email(to_email))
        return {
            "success": False,
            "status": "failed",
            "error": "SMTP settings are missing"
        }

    email = EmailMessage()
    email["Subject"] = subject or DEFAULT_EMAIL_SUBJECT
    email["From"] = from_email
    email["To"] = to_email
    email.set_content(message)

    logger.info("Sending email to %s via %s:%s", _mask_email(to_email), smtp_host, smtp_port)

    try:
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.starttls()
            server.login(smtp_username, smtp_password)
            server.send_message(email)

        logger.info("Email sent to %s", _mask_email(to_email))
        return {
            "success": True,
            "status": "sent",
            "provider": "smtp",
        }

    except Exception as error:
        logger.exception("Email send to %s failed: %s", _mask_email(to_email), error)
        return {
            "success": False,
            "status": "failed",
            "error": str(error)
        }


def _send_email_notification(subscription, message):
    if not subscription.email:
        logger.warning("Email skipped for subscription %s: no email address", subscription.id)
        return {
            "success": False,
            "status": "failed",
            "error": "Subscription has no email address"
        }

    return _smtp_send(subscription.email, DEFAULT_EMAIL_SUBJECT, message)


""" def _send_sms_placeholder(subscription, message):
    # this is intentionally isolated.
    # later we can replace only this function with HelloSMS/Twilio logic.
    if not subscription.phone:
        return {
            "success": False,
            "status": "failed",
            "error": "Subscription has no phone number"
        }

    print("\n--- SMS PLACEHOLDER ---")
    print(f"To phone: {subscription.phone}")
    print(f"Message: {message}")
    print("-----------------------\n")

    return {
        "success": True,
        "status": "prepared",
        "provider": "sms_placeholder",
    } """


def _send_sms_notification(subscription, message):
    # this sends an SMS through services/sms_provider.py. Live dispatch happens
    # whenever NOTIFICATION_MODE is not "console"; HELLOSMS_DRY_RUN then decides
    # test mode vs. a real message.

    if not subscription.phone:
        logger.warning("SMS skipped for subscription %s: no phone number", subscription.id)
        return {
            "success": False,
            "status": "failed",
            "provider": "sms",
            "error": "Subscription has no phone number"
        }

    logger.info("Sending SMS to %s for subscription %s",
                mask_phone_number(subscription.phone), subscription.id)

    sms_result = send_sms(
        to=subscription.phone,
        message=message,
        subject="World Heritage Alert"
    )

    if not sms_result.get("success"):
        logger.error(
            "SMS send to %s failed (status=%s): %s",
            mask_phone_number(subscription.phone),
            sms_result.get("status"),
            sms_result.get("error"),
        )
        return {
            "success": False,
            "status": sms_result.get("status", "failed"),
            "provider": sms_result.get("provider", "sms"),
            "error": sms_result.get("error", "SMS sending failed"),
            "http_status": sms_result.get("http_status"),
            "data": sms_result.get("data") or sms_result.get("provider_response")
        }

    logger.info(
        "SMS accepted for %s (status=%s, dry_run=%s)",
        mask_phone_number(subscription.phone),
        sms_result.get("status"),
        sms_result.get("dry_run"),
    )

    return {
        "success": True,
        "status": sms_result.get("status", "sent"),
        "provider": sms_result.get("provider", "sms"),
        "dry_run": sms_result.get("dry_run"),
        "message_ids": sms_result.get("message_ids", []),
        "message_count": sms_result.get("message_count"),
    }

def send_notification(subscription, channel, message):
    mode = current_app.config.get("NOTIFICATION_MODE", "console").lower()
    channel = (channel or "email").lower()

    logger.debug(
        "Dispatching %s notification for subscription %s (mode=%s)",
        channel, subscription.id, mode,
    )

    if mode == "console":
        return _send_console_notification(subscription, channel, message)

    if channel == "email":
        return _send_email_notification(subscription, message)

    if channel == "sms":
        return _send_sms_notification(subscription, message)

    logger.warning("Unsupported notification channel %r for subscription %s", channel, subscription.id)
    return {
        "success": False,
        "status": "failed",
        "error": "Unsupported notification channel"
    }


def _normalize_notification_channels(channel):
    channel = (channel or "both").strip().lower()

    if channel in ["both", "all", "email+sms", "email_sms"]:
        return ["email", "sms"]

    if channel in ["email", "sms"]:
        return [channel]

    return []


def _combine_channel_results(channel_results):
    success_count = sum(1 for result in channel_results if result.get("success"))
    total_count = len(channel_results)

    if total_count == 0:
        return {
            "success": False,
            "status": "failed",
            "provider": None,
            "error": "Unsupported notification channel",
        }

    if success_count == total_count:
        statuses = {result.get("status") for result in channel_results}

        return {
            "success": True,
            "status": "test_mode" if "test_mode" in statuses else "sent",
            "provider": "multi" if total_count > 1 else channel_results[0].get("provider"),
        }

    if success_count > 0:
        return {
            "success": False,
            "status": "partial",
            "provider": "multi",
            "error": "One or more notification channels failed",
        }

    first_error = next(
        (result.get("error") for result in channel_results if result.get("error")),
        "Notification failed",
    )

    return {
        "success": False,
        "status": "failed",
        "provider": "multi" if total_count > 1 else channel_results[0].get("provider"),
        "error": first_error,
    }


def send_notifications(subscription, channel, message):
    channels = _normalize_notification_channels(channel)

    if not channels:
        return {
            "success": False,
            "status": "failed",
            "provider": None,
            "error": "Unsupported notification channel",
            "results": [],
        }

    channel_results = []

    for notification_channel in channels:
        result = send_notification(subscription, notification_channel, message)
        channel_results.append({
            **result,
            "channel": notification_channel,
        })

    combined = _combine_channel_results(channel_results)
    combined["results"] = channel_results
    combined["channels"] = channels

    logger.info(
        "Notification for subscription %s over %s -> success=%s status=%s",
        subscription.id, channels, combined.get("success"), combined.get("status"),
    )

    return combined


def _log_channel_results(subscription_id, site_id, message, channel_results):
    logs = []

    for result in channel_results:
        log = _save_notification_log(
            subscription_id=subscription_id,
            site_id=site_id,
            channel=result.get("channel", "unknown"),
            status=result.get("status", "failed"),
            message=message if result.get("success") else result.get("error", "Notification failed"),
        )
        logs.append(log)

    return logs


def run_proximity_check(subscription_id, latitude, longitude, channel="both"):
    radius_km = current_app.config.get("NOTIFICATION_RADIUS_KM", 150)

    subscription = Subscription.query.get(subscription_id)

    if not subscription:
        return {
            "success": False,
            "triggered": False,
            "error": "Subscription not found"
        }

    if not subscription.active:
        return {
            "success": True,
            "triggered": False,
            "reason": "Subscription is not active",
            "subscription": subscription.to_dict()
        }

    nearest_site = find_nearest_site(latitude, longitude)

    if not nearest_site:
        return {
            "success": True,
            "triggered": False,
            "reason": "No World Heritage site found"
        }

    distance_km = nearest_site.get("distance_km")

    if distance_km is None or float(distance_km) > float(radius_km):
        return {
            "success": True,
            "triggered": False,
            "reason": "Nearest site is outside notification radius",
            "radius_km": radius_km,
            "nearest_site": nearest_site
        }

    muted_site_ids = _get_muted_site_ids(subscription)

    if str(nearest_site["id"]) in muted_site_ids:
        return {
            "success": True,
            "triggered": False,
            "reason": "Subscriber muted this site",
            "nearest_site": nearest_site
        }

    if _recent_notification_exists(subscription.id, nearest_site["id"]):
        return {
            "success": True,
            "triggered": False,
            "reason": "Notification already sent recently for this site",
            "nearest_site": nearest_site
        }

    message = _build_notification_message(nearest_site, subscription.id)
    send_result = send_notifications(subscription, channel, message)
    logs = _log_channel_results(
        subscription_id=subscription.id,
        site_id=nearest_site["id"],
        message=message,
        channel_results=send_result.get("results", []),
    )

    return {
        "success": send_result.get("success", False),
        "triggered": any(result.get("success") for result in send_result.get("results", [])),
        "provider": send_result.get("provider"),
        "status": send_result.get("status"),
        "channels": send_result.get("channels", []),
        "results": send_result.get("results", []),
        "radius_km": radius_km,
        "nearest_site": nearest_site,
        "landing_page": _build_landing_page_link(nearest_site["id"], subscription.id),
        "message": message,
        "log": logs[0].to_dict() if logs else None,
        "logs": [log.to_dict() for log in logs],
        "error": send_result.get("error"),
    }


def send_manual_notification(subscription_id, site_id, channel="both", force=False):
    from services.site_service import get_site_by_id

    subscription = Subscription.query.get(subscription_id)

    if not subscription:
        return {
            "success": False,
            "error": "Subscription not found"
        }

    if not subscription.active:
        return {
            "success": False,
            "error": "Subscription is not active"
        }

    site = get_site_by_id(site_id)

    if not site:
        return {
            "success": False,
            "error": "Site not found"
        }

    if not force and _recent_notification_exists(subscription.id, site["id"]):
        return {
            "success": True,
            "triggered": False,
            "reason": "Notification already sent recently for this site",
            "site": site,
            "landing_page": _build_landing_page_link(site["id"], subscription.id),
        }

    message = _build_notification_message(site, subscription.id)
    send_result = send_notifications(subscription, channel, message)
    logs = _log_channel_results(
        subscription_id=subscription.id,
        site_id=site["id"],
        message=message,
        channel_results=send_result.get("results", []),
    )

    return {
            "success": send_result.get("success", False),
            "provider": send_result.get("provider"),
            "status": send_result.get("status"),
            "channels": send_result.get("channels", []),
            "results": send_result.get("results", []),
            "site": site,
            "landing_page": _build_landing_page_link(site["id"], subscription.id),
            "message": message,
            "log": logs[0].to_dict() if logs else None,
            "logs": [log.to_dict() for log in logs],
            "error": send_result.get("error"),
    }


def get_notification_logs(subscription_id):
    logs = NotificationLog.query.filter_by(
        subscription_id=subscription_id
    ).order_by(NotificationLog.created_at.desc()).all()

    return [log.to_dict() for log in logs]


# ---------------------------------------------------------------------------
# Provider-agnostic direct send (POST /api/notification/send)
# ---------------------------------------------------------------------------

VALID_CHANNELS = {"sms", "email"}

_PHONE_PATTERN = re.compile(r"^\+\d{8,15}$")
_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# In-memory cooldown tracking for the direct endpoint, keyed by
# (user_id or recipient, site_id). The subscription flow uses NotificationLog
# instead; direct sends have no subscription row to log against.
_direct_cooldowns = {}


def _is_valid_recipient(channel, to):
    if channel == "sms":
        return bool(_PHONE_PATTERN.match(to))

    if channel == "email":
        return bool(_EMAIL_PATTERN.match(to))

    return False


def _direct_cooldown_active(key):
    last_sent = _direct_cooldowns.get(key)

    if not last_sent:
        return False

    cooldown_hours = current_app.config.get("NOTIFICATION_COOLDOWN_HOURS", 24)
    return _utc_now() - last_sent < timedelta(hours=cooldown_hours)


def send_direct_notification(channel, to, message, subject=None, user_id=None, site_id=None):
    """
    Provider-agnostic single-message send used by POST /api/notification/send.

    Returns a small dict the route maps to the shared response contract:
      {"ok": True, "channel": "<channel>"}  -> 200
      {"error": "invalid_type"}             -> 400
      {"error": "invalid_recipient"}        -> 400
      {"error": "invalid_message"}          -> 400
      {"error": "cooldown"}                 -> 429
      {"error": "server_error"}             -> 500
    The internal provider (SMTP, HelloSMS, ...) is never revealed.
    """

    channel = (channel or "").strip().lower()
    if channel not in VALID_CHANNELS:
        logger.warning("Direct send rejected: invalid channel %r", channel)
        return {"error": "invalid_type"}

    to = (to or "").strip()
    if not _is_valid_recipient(channel, to):
        logger.warning("Direct %s send rejected: invalid recipient", channel)
        return {"error": "invalid_recipient"}

    if not str(message or "").strip():
        logger.warning("Direct %s send rejected: empty message", channel)
        return {"error": "invalid_message"}

    masked_to = _mask_email(to) if channel == "email" else mask_phone_number(to)

    # user_id and site_id are optional, but when a site_id is present we use it
    # (with user_id or the recipient) as the anti-spam cooldown key.
    cooldown_key = None
    if site_id:
        cooldown_key = (str(user_id or to), str(site_id))
        if _direct_cooldown_active(cooldown_key):
            logger.info("Direct %s send to %s blocked by cooldown (site %s)", channel, masked_to, site_id)
            return {"error": "cooldown"}

    logger.info("Direct %s send to %s (site=%s)", channel, masked_to, site_id)

    if channel == "email":
        result = _smtp_send(to, subject, message)
    else:
        result = send_sms(to=to, message=message, subject=subject or "World Heritage Alert")

    if not result.get("success"):
        logger.error(
            "Direct %s send to %s failed (status=%s): %s",
            channel, masked_to, result.get("status"), result.get("error"),
        )
        return {"error": "server_error"}

    if cooldown_key:
        _direct_cooldowns[cooldown_key] = _utc_now()

    logger.info("Direct %s send to %s succeeded", channel, masked_to)
    return {"ok": True, "channel": channel}
