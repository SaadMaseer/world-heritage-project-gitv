from pathlib import Path
import hashlib
import json
import os
import ssl
import uuid

import certifi
import requests
import stripe
from flask import current_app
from requests.adapters import HTTPAdapter

SERVER_AUTH_OID = "1.3.6.1.5.5.7.3.1"
WINDOWS_STRIPE_CA_BUNDLE = "stripe-windows-ca-bundle.pem"


class StripeTlsAdapter(HTTPAdapter):
    def __init__(self, ca_bundle_path, relax_x509_strict=False):
        self.ca_bundle_path = ca_bundle_path
        self.relax_x509_strict = relax_x509_strict
        super().__init__()

    def init_poolmanager(self, connections, maxsize, block=False, **pool_kwargs):
        ssl_context = ssl.create_default_context(cafile=self.ca_bundle_path)

        if self.relax_x509_strict and hasattr(ssl, "VERIFY_X509_STRICT"):
            ssl_context.verify_flags &= ~ssl.VERIFY_X509_STRICT

        pool_kwargs["ssl_context"] = ssl_context
        return super().init_poolmanager(connections, maxsize, block=block, **pool_kwargs)


def windows_cert_is_trusted_for_server_auth(trust):
    return trust is True or (
        isinstance(trust, (set, frozenset)) and SERVER_AUTH_OID in trust
    )


def build_windows_ca_bundle():
    if os.name != "nt" or not hasattr(ssl, "enum_certificates"):
        return {
            "success": False,
            "error": "STRIPE_CA_BUNDLE=windows is only supported on Windows."
        }

    pem_blocks = set()

    for store_name in ("ROOT", "CA"):
        for cert_bytes, encoding, trust in ssl.enum_certificates(store_name):
            if encoding == "x509_asn" and windows_cert_is_trusted_for_server_auth(trust):
                pem_blocks.add(ssl.DER_cert_to_PEM_cert(cert_bytes))

    if not pem_blocks:
        return {
            "success": False,
            "error": "No trusted Windows CA certificates were found for Stripe."
        }

    bundle_path = Path(current_app.instance_path) / WINDOWS_STRIPE_CA_BUNDLE
    bundle_path.parent.mkdir(parents=True, exist_ok=True)

    base_bundle = Path(certifi.where()).read_text(encoding="ascii")
    bundle_path.write_text(
        f"{base_bundle}\n{''.join(sorted(pem_blocks))}",
        encoding="ascii"
    )

    return {
        "success": True,
        "path": str(bundle_path),
        "relax_x509_strict": True
    }


def get_stripe_ca_bundle_path():
    configured_path = str(current_app.config.get("STRIPE_CA_BUNDLE") or "").strip()

    if not configured_path or configured_path.lower() == "certifi":
        return {
            "success": True,
            "path": certifi.where(),
            "relax_x509_strict": bool(current_app.config.get("STRIPE_RELAX_X509_STRICT"))
        }

    if configured_path.lower() in {"windows", "system", "os"}:
        return build_windows_ca_bundle()

    ca_bundle_path = Path(configured_path).expanduser()

    if not ca_bundle_path.exists():
        return {
            "success": False,
            "error": f"Stripe CA bundle was not found: {configured_path}"
        }

    return {
        "success": True,
        "path": str(ca_bundle_path),
        "relax_x509_strict": bool(current_app.config.get("STRIPE_RELAX_X509_STRICT"))
    }


def configure_stripe_http_client(ca_bundle):
    session = requests.Session()
    adapter = StripeTlsAdapter(
        ca_bundle_path=ca_bundle["path"],
        relax_x509_strict=ca_bundle.get("relax_x509_strict", False)
    )

    for stripe_origin in (
        "https://api.stripe.com/",
        "https://connect.stripe.com/",
        "https://files.stripe.com/",
    ):
        session.mount(stripe_origin, adapter)

    stripe.default_http_client = stripe.RequestsClient(
        session=session,
        verify_ssl_certs=True
    )


def configure_stripe():
    stripe_secret_key = current_app.config.get("STRIPE_SECRET_KEY")

    if not stripe_secret_key:
        return {
            "success": False,
            "error": "Stripe secret key is missing. Check your .env file."
        }

    ca_bundle = get_stripe_ca_bundle_path()

    if not ca_bundle["success"]:
        return ca_bundle

    stripe.api_key = stripe_secret_key
    stripe.ca_bundle_path = ca_bundle["path"]
    configure_stripe_http_client(ca_bundle)

    return {
        "success": True
    }


def payment_intent_response(intent, subscription):
    return {
        "success": True,
        "client_secret": stripe_object_value(intent, "client_secret"),
        "payment_intent_id": stripe_object_value(intent, "id"),
        "publishable_key": current_app.config.get("STRIPE_PUBLISHABLE_KEY"),
        "subscription_id": subscription.id,
    }


def payment_intent_parameters(subscription):
    return {
        "amount": 4900,
        "currency": "sek",
        "payment_method_types": ["card"],
        "receipt_email": subscription.email,
        "metadata": {
            "subscription_id": str(subscription.id),
            "site_id": subscription.selected_site_id or "",
            "project": "world-heritage-project",
            "bankid_verified": "true",
        },
    }


def payment_intent_request_fingerprint(parameters):
    serialized = json.dumps(
        parameters,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def prepare_payment_intent_idempotency(subscription, parameters):
    fingerprint = payment_intent_request_fingerprint(parameters)

    if (
        not subscription.stripe_payment_idempotency_key
        or subscription.stripe_payment_request_fingerprint != fingerprint
    ):
        subscription.stripe_payment_idempotency_key = (
            f"world-heritage-payment-intent-{uuid.uuid4()}"
        )
        subscription.stripe_payment_request_fingerprint = fingerprint

        from models.database import db
        db.session.commit()

    return subscription.stripe_payment_idempotency_key


def create_payment_intent(subscription):
    stripe_config = configure_stripe()

    if not stripe_config["success"]:
        return stripe_config

    if not current_app.config.get("STRIPE_PUBLISHABLE_KEY"):
        return {
            "success": False,
            "error": "Stripe publishable key is missing. Check your .env file."
        }

    if subscription.stripe_payment_intent_id:
        existing_intent = retrieve_payment_intent(subscription.stripe_payment_intent_id)

        if existing_intent["success"]:
            return payment_intent_response(existing_intent["payment_intent"], subscription)

        return existing_intent

    parameters = payment_intent_parameters(subscription)
    idempotency_key = prepare_payment_intent_idempotency(subscription, parameters)

    try:
        intent = stripe.PaymentIntent.create(
            **parameters,
            idempotency_key=idempotency_key,
        )

        subscription.stripe_payment_intent_id = stripe_object_value(intent, "id")
        subscription.stripe_payment_status = stripe_object_value(intent, "status", "requires_payment_method")

        from models.database import db
        db.session.commit()

        return payment_intent_response(intent, subscription)

    except stripe.error.StripeError as error:
        return {
            "success": False,
            "error": str(error)
        }

def stripe_object_to_dict(value):
    if isinstance(value, dict):
        return value

    for method_name in ("to_dict_recursive", "to_dict"):
        method = getattr(value, method_name, None)

        if callable(method):
            return method()

    return value


def stripe_object_value(value, key, default=None):
    if isinstance(value, dict):
        return value.get(key, default)

    try:
        return value[key]
    except (KeyError, TypeError):
        pass

    return getattr(value, key, default)


def retrieve_payment_intent(payment_intent_id):
    stripe_config = configure_stripe()

    if not stripe_config["success"]:
        return stripe_config

    if not payment_intent_id:
        return {
            "success": False,
            "error": "payment_intent_id is required"
        }

    try:
        intent = stripe.PaymentIntent.retrieve(payment_intent_id)

        return {
            "success": True,
            "payment_intent": stripe_object_to_dict(intent)
        }

    except stripe.error.StripeError as error:
        return {
            "success": False,
            "error": str(error)
        }
