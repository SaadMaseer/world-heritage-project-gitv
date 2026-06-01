from app import create_app
import certifi
from pathlib import Path
import stripe
import time

from bankid.bankid_service import BANKID_SESSION_KEY
from models.database import db, Subscription
from services.payment_service import configure_stripe, retrieve_payment_intent


class StripeLikeObject:
    def __init__(self, data):
        self.data = data

    def __getitem__(self, key):
        return self.data[key]

    def __getattr__(self, key):
        try:
            return self.data[key]
        except KeyError as error:
            raise AttributeError(key) from error


def test_checkout_requires_contact_value():
    app = create_app()
    client = app.test_client()

    response = client.post(
        "/api/payments/checkout",
        json={"contact_type": "email"},
    )

    data = response.get_json()

    assert response.status_code == 400
    assert data["success"] is False
    assert "required" in data["error"].lower()


def test_payment_page_contains_bankid_and_stripe_steps():
    app = create_app(testing=True)
    client = app.test_client()

    response = client.get("/payment")
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'id="personalNumberInput"' in html
    assert 'id="stripePaymentForm"' in html
    assert 'src="/js/payment.js"' in html


def test_payment_card_field_is_mounted_after_form_is_revealed():
    payment_script = Path("frontend/js/payment.js").read_text(encoding="utf-8")

    reveal_form = 'stripePaymentForm.classList.remove("hidden")'
    mount_card = 'cardElement.mount("#cardElement")'

    assert payment_script.index(reveal_form) < payment_script.index(mount_card)
    assert 'cardElement.on("ready"' in payment_script
    assert "cardElement.focus()" in payment_script


def test_checkout_requires_valid_contact_type():
    #app = create_app()
    app = create_app(testing=True)
    client = app.test_client()

    response = client.post(
        "/api/payments/checkout",
        json={
            "contact_value": "test@example.com",
            "contact_type": "wrong",
        },
    )

    data = response.get_json()

    assert response.status_code == 400
    assert data["success"] is False
    assert "contact_type" in data["error"]


def test_stripe_uses_certifi_ca_bundle_by_default():
    app = create_app(testing=True)
    app.config["STRIPE_SECRET_KEY"] = "sk_test_dummy"
    app.config["STRIPE_CA_BUNDLE"] = ""

    with app.app_context():
        result = configure_stripe()

    assert result["success"] is True
    assert stripe.ca_bundle_path == certifi.where()
    assert stripe.default_http_client is not None


def test_stripe_rejects_missing_custom_ca_bundle():
    app = create_app(testing=True)
    app.config["STRIPE_SECRET_KEY"] = "sk_test_dummy"
    app.config["STRIPE_CA_BUNDLE"] = "missing-local-ca.pem"

    with app.app_context():
        result = configure_stripe()

    assert result["success"] is False
    assert "CA bundle" in result["error"]


def test_stripe_accepts_certifi_ca_bundle_mode():
    app = create_app(testing=True)
    app.config["STRIPE_SECRET_KEY"] = "sk_test_dummy"
    app.config["STRIPE_CA_BUNDLE"] = "certifi"

    with app.app_context():
        result = configure_stripe()

    assert result["success"] is True
    assert stripe.ca_bundle_path == certifi.where()


def test_retrieve_payment_intent_returns_plain_dict(monkeypatch):
    app = create_app(testing=True)

    class StripeSessionObject:
        def to_dict_recursive(self):
            return {
                "id": "pi_test_123",
                "status": "succeeded",
                "metadata": {"site_id": "558"},
            }

    monkeypatch.setattr(
        "services.payment_service.configure_stripe",
        lambda: {"success": True},
    )
    monkeypatch.setattr(
        stripe.PaymentIntent,
        "retrieve",
        lambda payment_intent_id: StripeSessionObject(),
    )

    with app.app_context():
        result = retrieve_payment_intent("pi_test_123")

    assert result["success"] is True
    assert result["payment_intent"] == {
        "id": "pi_test_123",
        "status": "succeeded",
        "metadata": {"site_id": "558"},
    }


def test_verify_payment_intent_accepts_stripe_object_without_get(monkeypatch):
    app = create_app(testing=True)

    with app.app_context():
        subscription = Subscription(
            email="test@example.com",
            phone="+46701234567",
            active=False,
            selected_site_id="558",
            stripe_payment_status="requires_payment_method",
        )
        db.session.add(subscription)
        db.session.commit()

        fake_session = StripeLikeObject({
            "id": "pi_test_object",
            "status": "succeeded",
            "customer": "cus_test",
            "metadata": StripeLikeObject({
                "subscription_id": str(subscription.id),
            }),
        })

        monkeypatch.setattr(
            "routes.payment_routes.retrieve_payment_intent",
            lambda payment_intent_id: {"success": True, "payment_intent": fake_session},
        )

        client = app.test_client()
        response = client.get("/api/payments/verify-intent/pi_test_object")
        data = response.get_json()

    assert response.status_code == 200
    assert data["success"] is True
    assert data["payment_status"] == "succeeded"
    assert data["site_id"] == "558"
    assert data["subscription"]["active"] is True


def test_payment_intent_requires_completed_bankid(monkeypatch):
    app = create_app(testing=True)
    client = app.test_client()
    create_calls = []

    checkout_response = client.post("/api/payments/checkout", json={
        "email": "test@example.com",
        "phone": "+46701234567",
        "site_id": "558",
    })

    monkeypatch.setattr(
        "routes.payment_routes.create_payment_intent",
        lambda subscription: create_calls.append(subscription),
    )

    response = client.post("/api/payments/payment-intent")
    data = response.get_json()

    assert checkout_response.status_code == 200
    assert response.status_code == 403
    assert data["success"] is False
    assert "BankID" in data["error"]
    assert create_calls == []


def test_payment_intent_consumes_completed_bankid(monkeypatch):
    app = create_app(testing=True)
    client = app.test_client()

    checkout_response = client.post("/api/payments/checkout", json={
        "email": "test@example.com",
        "phone": "+46701234567",
        "site_id": "558",
    })
    subscription_id = checkout_response.get_json()["subscription_id"]

    with client.session_transaction() as flask_session:
        flask_session[BANKID_SESSION_KEY] = {
            "order_ref": "order-test-123",
            "verified": True,
            "verified_at": time.time(),
        }

    monkeypatch.setattr(
        "routes.payment_routes.create_payment_intent",
        lambda subscription: {
            "success": True,
            "client_secret": "pi_test_secret_test",
            "payment_intent_id": "pi_test_123",
            "publishable_key": "pk_test_dummy",
            "subscription_id": subscription.id,
        },
    )

    response = client.post("/api/payments/payment-intent")
    data = response.get_json()

    assert response.status_code == 200
    assert data["payment_intent_id"] == "pi_test_123"
    assert data["subscription_id"] == subscription_id

    with client.session_transaction() as flask_session:
        assert BANKID_SESSION_KEY not in flask_session
        assert flask_session["payment_checkout"]["payment_intent_id"] == "pi_test_123"


def test_verify_payment_intent_activates_subscription(monkeypatch):
    app = create_app(testing=True)

    with app.app_context():
        subscription = Subscription(
            email="test@example.com",
            phone="+46701234567",
            active=False,
            selected_site_id="558",
            stripe_payment_status="requires_payment_method",
            stripe_payment_intent_id="pi_test_123",
        )
        db.session.add(subscription)
        db.session.commit()

        monkeypatch.setattr(
            "routes.payment_routes.retrieve_payment_intent",
            lambda payment_intent_id: {
                "success": True,
                "payment_intent": {
                    "id": payment_intent_id,
                    "status": "succeeded",
                    "customer": "cus_test",
                    "metadata": {
                        "subscription_id": str(subscription.id),
                    },
                },
            },
        )

        client = app.test_client()
        response = client.get("/api/payments/verify-intent/pi_test_123")
        data = response.get_json()

    assert response.status_code == 200
    assert data["payment_status"] == "succeeded"
    assert data["subscription"]["active"] is True
