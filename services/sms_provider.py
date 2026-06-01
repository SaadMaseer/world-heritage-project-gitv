# this service sends SMS messages through the selected SMS provider

import os
import ssl
from typing import Dict, Any

import requests
from flask import current_app, has_app_context
from requests.adapters import HTTPAdapter


HELLOSMS_SEND_URL = "https://api.hellosms.se/v1/sms/send/"


class HelloSmsTlsAdapter(HTTPAdapter):
    def init_poolmanager(self, connections, maxsize, block=False, **pool_kwargs):
        # HelloSMS' certificate chain is accepted by Windows but can be rejected
        # by Python/OpenSSL in strict mode. This keeps verification enabled while
        # using the OS trust store and relaxing only that strict-chain flag.
        ssl_context = ssl.create_default_context()

        if hasattr(ssl, "VERIFY_X509_STRICT"):
            ssl_context.verify_flags &= ~ssl.VERIFY_X509_STRICT

        pool_kwargs["ssl_context"] = ssl_context
        return super().init_poolmanager(connections, maxsize, block=block, **pool_kwargs)


def create_hellosms_session() -> requests.Session:
    session = requests.Session()
    session.mount("https://api.hellosms.se/", HelloSmsTlsAdapter())
    return session


def get_setting(name: str, default: Any = "") -> Any:
    if has_app_context():
        return current_app.config.get(name, default)

    return os.getenv(name, default)


def send_sms(to: str, message: str, subject: str = "World Heritage Alert") -> Dict[str, Any]:
    """
    Send an SMS through the configured SMS provider (HelloSMS).

    Whether a real message is sent or only simulated is controlled by
    HELLOSMS_DRY_RUN in .env (true = test mode, false = real send). This is
    independent of NOTIFICATION_MODE, which only decides console vs. live
    dispatch in notification_service.
    """

    return send_with_hellosms(to=to, message=message, subject=subject)


def send_with_hellosms(to: str, message: str, subject: str = "World Heritage Alert") -> Dict[str, Any]:
    """
    Send SMS using HelloSMS.

    HelloSMS API:
    POST https://api.hellosms.se/v1/sms/send/
    Auth: HTTP Basic Auth
    Body: JSON
    """

    username = get_setting("HELLOSMS_USERNAME")
    password = get_setting("HELLOSMS_PASSWORD")
    sender = get_setting("HELLOSMS_FROM", "WorldHeritage")
    dry_run = get_setting("HELLOSMS_DRY_RUN", True)

    if isinstance(dry_run, str):
        dry_run = dry_run.strip().lower() == "true"

    if not username or not password:
        return {
            "success": False,
            "provider": "hellosms",
            "status": "missing_credentials",
            "error": "HELLOSMS_USERNAME or HELLOSMS_PASSWORD is missing",
        }

    if not to:
        return {
            "success": False,
            "provider": "hellosms",
            "status": "missing_recipient",
            "error": "Recipient phone number is missing",
        }

    if not message:
        return {
            "success": False,
            "provider": "hellosms",
            "status": "missing_message",
            "error": "SMS message is missing",
        }

    payload = {
        "to": normalize_phone_number(to),
        "from": sender,
        "subject": subject,
        "message": message,
        "testMode": dry_run,
    }

    try:
        session = create_hellosms_session()
        response = session.post(
            HELLOSMS_SEND_URL,
            json=payload,
            auth=(username, password),
            headers={"Content-Type": "application/json"},
            timeout=10,
        )

        response_data = parse_json_response(response)

        if response.status_code == 200 and response_data.get("status") == "success":
            return {
                "success": True,
                "provider": "hellosms",
                "status": "sent" if not dry_run else "test_mode",
                "dry_run": dry_run,
                "to": mask_phone_number(to),
                "message_count": response_data.get("messageCount"),
                "text_length": response_data.get("textLength"),
                "message_ids": mask_message_ids(response_data.get("messageIds", [])),
                "provider_response": response_data.get("statusText"),
            }

        return {
            "success": False,
            "provider": "hellosms",
            "status": "failed",
            "dry_run": dry_run,
            "http_status": response.status_code,
            "to": mask_phone_number(to),
            "error": response_data.get("statusText", "HelloSMS request failed"),
            "provider_response": response_data,
        }

    except requests.RequestException as error:
        return {
            "success": False,
            "provider": "hellosms",
            "status": "request_error",
            "dry_run": dry_run,
            "to": mask_phone_number(to),
            "error": str(error),
        }


def parse_json_response(response: requests.Response) -> Dict[str, Any]:
    """
    Safely parse provider JSON response.
    """

    try:
        return response.json()
    except ValueError:
        return {
            "status": "failed",
            "statusText": response.text,
        }


def normalize_phone_number(phone: str) -> str:
    """
    Normalize Swedish phone numbers.

    HelloSMS accepts many formats, but +467... is safer.
    """

    clean_phone = str(phone).strip().replace(" ", "").replace("-", "")

    if clean_phone.startswith("+"):
        return clean_phone

    if clean_phone.startswith("00"):
        return f"+{clean_phone[2:]}"

    if clean_phone.startswith("0"):
        return f"+46{clean_phone[1:]}"

    return clean_phone


def mask_phone_number(phone: str) -> str:
    """
    Hide most of the phone number in logs and API responses.
    """

    clean_phone = str(phone).strip()

    if len(clean_phone) <= 4:
        return "****"

    return f"{clean_phone[:3]}****{clean_phone[-2:]}"


def mask_message_ids(message_ids):
    if not isinstance(message_ids, list):
        return []

    masked_items = []

    for item in message_ids:
        if isinstance(item, dict):
            masked_item = item.copy()

            if "to" in masked_item:
                masked_item["to"] = mask_phone_number(masked_item["to"])

            masked_items.append(masked_item)
        else:
            masked_items.append(item)

    return masked_items
