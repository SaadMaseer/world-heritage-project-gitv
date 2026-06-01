import os
import requests
from requests.auth import HTTPBasicAuth


ELKS_SMS_URL = "https://api.46elks.com/a1/sms"


def _env_bool(name, default=False):
    value = os.getenv(name)

    if value is None:
        return default

    return value.strip().lower() in ["1", "true", "yes", "on"]


def send_sms(to_phone, message, subject="World Heritage Alert"):
    """
    send an SMS using the selected notification mode.

    this keeps SMS provider logic outside the notification service.
    console mode is safe for local testing.
    46elks mode sends the message through the 46elks API.
    """

    notification_mode = os.getenv("NOTIFICATION_MODE", "console").lower()

    if notification_mode == "console":
        print("=== CONSOLE SMS ===")
        print(f"To: {to_phone}")
        print(f"Subject: {subject}")
        print(f"Message: {message}")
        print("===================")

        return {
            "success": True,
            "provider": "console",
            "status": "prepared",
            "message": "SMS prepared in console mode."
        }

    if notification_mode == "46elks":
        return send_sms_with_46elks(
            to_phone=to_phone,
            message=message
        )

    return {
        "success": False,
        "provider": notification_mode,
        "status": "failed",
        "message": f"Unknown NOTIFICATION_MODE: {notification_mode}"
    }


def send_sms_with_46elks(to_phone, message):
    """
    send SMS through 46elks API.

    46elks requires:
    - POST request
    - Basic Auth
    - form data: to, from, message
    """

    username = os.getenv("ELKS_USERNAME")
    password = os.getenv("ELKS_PASSWORD")
    sender = os.getenv("ELKS_FROM", "ElksWelcome")
    dry_run = _env_bool("ELKS_DRY_RUN", default=True)

    if not username or not password:
        return {
            "success": False,
            "provider": "46elks",
            "status": "failed",
            "message": "Missing ELKS_USERNAME or ELKS_PASSWORD in .env."
        }

    if not to_phone:
        return {
            "success": False,
            "provider": "46elks",
            "status": "failed",
            "message": "Missing phone number."
        }

    if not message:
        return {
            "success": False,
            "provider": "46elks",
            "status": "failed",
            "message": "Missing SMS message."
        }

    payload = {
        "to": to_phone,
        "from": sender,
        "message": message
    }

    if dry_run:
        payload["dryrun"] = "yes"

    try:
        response = requests.post(
            ELKS_SMS_URL,
            data=payload,
            auth=HTTPBasicAuth(username, password),
            timeout=15
        )

        try:
            response_data = response.json()
        except ValueError:
            response_data = {
                "raw_response": response.text
            }

        if response.status_code in [200, 201]:
            return {
                "success": True,
                "provider": "46elks",
                "status": "dry_run" if dry_run else "sent",
                "message": "SMS request accepted by 46elks.",
                "data": response_data
            }

        return {
            "success": False,
            "provider": "46elks",
            "status": "failed",
            "message": "46elks request failed.",
            "http_status": response.status_code,
            "data": response_data
        }

    except requests.RequestException as error:
        return {
            "success": False,
            "provider": "46elks",
            "status": "failed",
            "message": f"Could not connect to 46elks: {str(error)}"
        }