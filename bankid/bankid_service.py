from datetime import datetime, timezone
import hashlib
import hmac
from pathlib import Path
import re
import time
from urllib.parse import urlparse

import requests
from flask import current_app, session


BANKID_SESSION_KEY = "bankid_verification"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
EXPECTED_PEM_HEADERS = {
    "BANKID_CERT_PATH": ("-----BEGIN CERTIFICATE-----",),
    "BANKID_KEY_PATH": (
        "-----BEGIN PRIVATE KEY-----",
        "-----BEGIN RSA PRIVATE KEY-----",
        "-----BEGIN EC PRIVATE KEY-----",
        "-----BEGIN ENCRYPTED PRIVATE KEY-----",
    ),
    "BANKID_CA_PATH": ("-----BEGIN CERTIFICATE-----",),
}


class BankIdError(Exception):
    """Raised when a BankID request cannot be completed safely."""


def normalize_personal_number(personal_number):
    normalized = re.sub(r"[\s-]", "", str(personal_number or ""))

    if not re.fullmatch(r"\d{12}", normalized):
        raise ValueError("Personal number must contain 12 digits in YYYYMMDDXXXX format.")

    return normalized


def personal_number_digest(personal_number):
    secret_key = str(current_app.config["SECRET_KEY"]).encode("utf-8")
    return hmac.new(secret_key, personal_number.encode("ascii"), hashlib.sha256).hexdigest()


def resolve_project_path(config_key):
    configured_path = Path(str(current_app.config[config_key])).expanduser()

    if not configured_path.is_absolute():
        configured_path = PROJECT_ROOT / configured_path

    if not configured_path.is_file():
        raise BankIdError(f"BankID certificate file was not found: {configured_path}")

    try:
        pem_content = configured_path.read_text(encoding="ascii")
    except UnicodeDecodeError as error:
        raise BankIdError(f"BankID certificate file is not PEM encoded: {configured_path}") from error

    if not pem_content.strip():
        raise BankIdError(
            f"BankID certificate file is empty: {configured_path}. "
            "Export or convert the BankID test certificate into this PEM file."
        )

    expected_headers = EXPECTED_PEM_HEADERS[config_key]

    if not any(header in pem_content for header in expected_headers):
        raise BankIdError(f"BankID certificate file is not valid PEM content: {configured_path}")

    return str(configured_path)


def bankid_request(endpoint, payload):
    base_url = str(current_app.config["BANKID_API_BASE_URL"]).rstrip("/")
    cert = (
        resolve_project_path("BANKID_CERT_PATH"),
        resolve_project_path("BANKID_KEY_PATH"),
    )
    verify = resolve_project_path("BANKID_CA_PATH")

    try:
        response = requests.post(
            f"{base_url}/{endpoint}",
            json=payload,
            cert=cert,
            verify=verify,
            timeout=current_app.config["BANKID_REQUEST_TIMEOUT_SECONDS"],
        )
    except requests.exceptions.SSLError as error:
        current_app.logger.exception("BankID TLS setup failed")
        hostname = urlparse(base_url).hostname or base_url
        raise BankIdError(
            "BankID TLS certificate verification failed. HTTPS/TLS inspection "
            "software, such as antivirus web scanning, may be replacing the "
            f"BankID server certificate. Exclude {hostname} from HTTPS scanning "
            "and try again. Do not add the inspection software's root "
            "certificate to the BankID trust store. If inspection is already "
            "disabled, check the RP certificate, private key, test CA "
            "certificate, and BANKID_API_BASE_URL."
        ) from error
    except requests.RequestException as error:
        current_app.logger.exception("BankID connection failed")
        raise BankIdError("Could not connect to the BankID service.") from error

    try:
        data = response.json()
    except ValueError as error:
        raise BankIdError("BankID returned an invalid response.") from error

    if not response.ok:
        error_code = data.get("errorCode", "unknown_error")
        details = data.get("details", "BankID rejected the request.")
        raise BankIdError(f"{error_code}: {details}")

    return data


def clear_bankid_verification():
    session.pop(BANKID_SESSION_KEY, None)
    session.modified = True


def start_authentication(personal_number):
    normalized_personal_number = normalize_personal_number(personal_number)
    clear_bankid_verification()

    data = bankid_request("auth", {
        "endUserIp": current_app.config["BANKID_END_USER_IP"],
    })

    order_ref = data.get("orderRef")

    if not order_ref:
        raise BankIdError("BankID did not return an order reference.")

    session[BANKID_SESSION_KEY] = {
        "order_ref": order_ref,
        "personal_number_digest": personal_number_digest(normalized_personal_number),
        "started_at": time.time(),
        "verified": False,
    }
    session.modified = True

    return {
        "orderRef": order_ref,
        "autoStartToken": data.get("autoStartToken"),
    }


def store_bankid_verification_result(order_ref):
    verification = session.get(BANKID_SESSION_KEY, {})

    if verification.get("order_ref") != order_ref:
        raise BankIdError("BankID order reference does not match the active session.")

    verification.update({
        "verified": True,
        "verified_at": time.time(),
        "verified_at_iso": datetime.now(timezone.utc).isoformat(),
    })
    session[BANKID_SESSION_KEY] = verification
    session.modified = True


def collect_authentication(order_ref=None):
    verification = session.get(BANKID_SESSION_KEY, {})
    active_order_ref = verification.get("order_ref")

    if not active_order_ref:
        raise BankIdError("No BankID authentication is active in this session.")

    if order_ref and order_ref != active_order_ref:
        raise BankIdError("BankID order reference does not match the active session.")

    data = bankid_request("collect", {"orderRef": active_order_ref})
    status = data.get("status")

    if status == "complete":
        completion_data = data.get("completionData", {})
        user = completion_data.get("user", {})
        personal_number = normalize_personal_number(user.get("personalNumber"))
        actual_digest = personal_number_digest(personal_number)
        expected_digest = verification.get("personal_number_digest", "")

        if not hmac.compare_digest(actual_digest, expected_digest):
            clear_bankid_verification()
            raise BankIdError("BankID identity does not match the entered personal number.")

        store_bankid_verification_result(active_order_ref)

    return {
        "orderRef": active_order_ref,
        "status": status,
        "hintCode": data.get("hintCode"),
    }


def is_bankid_verified():
    verification = session.get(BANKID_SESSION_KEY, {})

    if not verification.get("verified"):
        return False

    verified_at = verification.get("verified_at")

    if not verified_at:
        clear_bankid_verification()
        return False

    ttl_seconds = current_app.config["BANKID_VERIFICATION_TTL_SECONDS"]

    if time.time() - float(verified_at) > ttl_seconds:
        clear_bankid_verification()
        return False

    return True


def get_verified_personal_number_digest():
    if not is_bankid_verified():
        return None

    verification = session.get(BANKID_SESSION_KEY, {})
    return verification.get("personal_number_digest")


def consume_bankid_verification():
    if not is_bankid_verified():
        return False

    clear_bankid_verification()
    return True
