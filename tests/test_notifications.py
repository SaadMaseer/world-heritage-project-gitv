from app import create_app
from models.database import db, Subscription, NotificationLog
from services.notification_service import send_notification
from services.notification_service import send_notifications
from services.notification_service import send_manual_notification
from services.sms_provider import send_sms


def create_notification_app():
    app = create_app(testing=True)
    app.config["NOTIFICATION_MODE"] = "console"
    return app


def create_active_subscription():
    subscription = Subscription(
        email="test@example.com",
        phone="+46701234567",
        active=True,
        stripe_payment_status="paid",
        muted_site_ids="",
    )

    db.session.add(subscription)
    db.session.commit()

    return subscription


def test_notification_health():
    app = create_notification_app()
    client = app.test_client()

    response = client.get("/api/notifications/health")
    data = response.get_json()

    assert response.status_code == 200
    assert data["success"] is True


def test_proximity_check_requires_subscription_id():
    app = create_notification_app()
    client = app.test_client()

    response = client.post(
        "/api/notifications/proximity-check",
        json={"latitude": 56.1612, "longitude": 15.5869, "channel": "email"},
    )
    data = response.get_json()

    assert response.status_code == 400
    assert data["success"] is False


def test_proximity_check_triggers_notification():
    app = create_notification_app()

    with app.app_context():
        subscription = create_active_subscription()
        client = app.test_client()

        response = client.post(
            "/api/notifications/proximity-check",
            json={
                "subscription_id": subscription.id,
                "latitude": 56.1612,
                "longitude": 15.5869,
                "channel": "email",
            },
        )

        data = response.get_json()

        assert response.status_code == 200
        assert data["success"] is True
        assert data["triggered"] is True
        assert data["status"] in ["prepared", "sent"]

        logs = NotificationLog.query.filter_by(subscription_id=subscription.id).all()
        assert len(logs) >= 1


def test_proximity_check_defaults_to_email_and_sms():
    app = create_notification_app()

    with app.app_context():
        subscription = create_active_subscription()
        client = app.test_client()

        response = client.post(
            "/api/notifications/proximity-check",
            json={
                "subscription_id": subscription.id,
                "latitude": 56.1612,
                "longitude": 15.5869,
            },
        )

        data = response.get_json()

        assert response.status_code == 200
        assert data["success"] is True
        assert data["triggered"] is True
        assert data["channels"] == ["email", "sms"]

        logs = NotificationLog.query.filter_by(subscription_id=subscription.id).all()
        logged_channels = {log.channel for log in logs}

        assert logged_channels == {"email", "sms"}


def test_email_notification_uses_smtp_config(monkeypatch):
    app = create_notification_app()
    app.config.update(
        NOTIFICATION_MODE="hellosms",
        SMTP_HOST="smtp.example.com",
        SMTP_PORT=587,
        SMTP_USERNAME="smtp-user",
        SMTP_PASSWORD="smtp-password",
        SMTP_FROM_EMAIL="sender@example.com",
    )

    sent_messages = []

    class FakeSmtp:
        def __init__(self, host, port):
            self.host = host
            self.port = port

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

        def starttls(self):
            self.started_tls = True

        def login(self, username, password):
            self.username = username
            self.password = password

        def send_message(self, message):
            sent_messages.append({
                "host": self.host,
                "port": self.port,
                "username": self.username,
                "password": self.password,
                "to": message["To"],
                "from": message["From"],
                "body": message.get_content(),
            })

    monkeypatch.setattr("services.notification_service.smtplib.SMTP", FakeSmtp)

    with app.app_context():
        subscription = Subscription(email="reader@example.com", phone="+46701234567", active=True)
        result = send_notification(subscription, "email", "Test heritage message")

    assert result["success"] is True
    assert result["provider"] == "smtp"
    assert sent_messages[0]["to"] == "reader@example.com"
    assert sent_messages[0]["from"] == "sender@example.com"
    assert sent_messages[0]["username"] == "smtp-user"
    assert "Test heritage message" in sent_messages[0]["body"]


def test_sms_notification_uses_hellosms_config(monkeypatch):
    app = create_notification_app()
    app.config.update(
        NOTIFICATION_MODE="hellosms",
        HELLOSMS_USERNAME="hello-user",
        HELLOSMS_PASSWORD="hello-password",
        HELLOSMS_FROM="WorldHeritage",
        HELLOSMS_DRY_RUN=True,
    )

    sent_requests = []

    class FakeResponse:
        status_code = 200
        text = ""

        def json(self):
            return {
                "status": "success",
                "statusText": "Accepted",
                "messageCount": 1,
                "textLength": 21,
                "messageIds": ["test-message-id"],
            }

    class FakeSession:
        def post(self, url, json, auth, headers, timeout):
            sent_requests.append({
                "url": url,
                "json": json,
                "auth": auth,
                "headers": headers,
                "timeout": timeout,
            })
            return FakeResponse()

    monkeypatch.setattr("services.sms_provider.create_hellosms_session", lambda: FakeSession())

    with app.app_context():
        result = send_sms("+46701234567", "Test heritage message")

    assert result["success"] is True
    assert result["provider"] == "hellosms"
    assert result["status"] == "test_mode"
    assert sent_requests[0]["auth"] == ("hello-user", "hello-password")
    assert sent_requests[0]["json"]["to"] == "+46701234567"
    assert sent_requests[0]["json"]["from"] == "WorldHeritage"
    assert sent_requests[0]["json"]["testMode"] is True


def test_combined_notification_reports_sms_test_mode(monkeypatch):
    app = create_notification_app()
    app.config.update(
        NOTIFICATION_MODE="hellosms",
        SMTP_HOST="smtp.example.com",
        SMTP_PORT=587,
        SMTP_USERNAME="smtp-user",
        SMTP_PASSWORD="smtp-password",
        SMTP_FROM_EMAIL="sender@example.com",
        HELLOSMS_USERNAME="hello-user",
        HELLOSMS_PASSWORD="hello-password",
        HELLOSMS_FROM="WorldHeritage",
        HELLOSMS_DRY_RUN=True,
    )

    class FakeSmtp:
        def __init__(self, host, port):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

        def starttls(self):
            pass

        def login(self, username, password):
            pass

        def send_message(self, message):
            pass

    class FakeResponse:
        status_code = 200
        text = ""

        def json(self):
            return {
                "status": "success",
                "statusText": "Accepted",
                "messageCount": 1,
                "textLength": 21,
                "messageIds": ["test-message-id"],
            }

    monkeypatch.setattr("services.notification_service.smtplib.SMTP", FakeSmtp)
    class FakeSession:
        def post(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setattr("services.sms_provider.create_hellosms_session", lambda: FakeSession())

    with app.app_context():
        subscription = Subscription(email="reader@example.com", phone="+46701234567", active=True)
        result = send_notifications(subscription, "both", "Test heritage message")

    assert result["success"] is True
    assert result["status"] == "test_mode"
    assert {item["channel"] for item in result["results"]} == {"email", "sms"}


def test_manual_notification_respects_cooldown():
    app = create_notification_app()

    with app.app_context():
        subscription = create_active_subscription()

        first_result = send_manual_notification(
            subscription_id=subscription.id,
            site_id="karlskrona",
            channel="email",
        )
        second_result = send_manual_notification(
            subscription_id=subscription.id,
            site_id="karlskrona",
            channel="email",
        )

        logs = NotificationLog.query.filter_by(subscription_id=subscription.id).all()

        assert first_result["success"] is True
        assert second_result["success"] is True
        assert second_result["triggered"] is False
        assert "recently" in second_result["reason"]
        assert len(logs) == 1


def test_proximity_check_cooldown_blocks_second_notification():
    app = create_notification_app()

    with app.app_context():
        subscription = create_active_subscription()
        client = app.test_client()

        first_response = client.post(
            "/api/notifications/proximity-check",
            json={
                "subscription_id": subscription.id,
                "latitude": 56.1612,
                "longitude": 15.5869,
                "channel": "email",
            },
        )

        second_response = client.post(
            "/api/notifications/proximity-check",
            json={
                "subscription_id": subscription.id,
                "latitude": 56.1612,
                "longitude": 15.5869,
                "channel": "email",
            },
        )

        first_data = first_response.get_json()
        second_data = second_response.get_json()

        assert first_data["triggered"] is True
        assert second_data["triggered"] is False
        assert "recently" in second_data["reason"]


# ---------------------------------------------------------------------------
# Shared, provider-agnostic endpoint: POST /api/notification/send
# ---------------------------------------------------------------------------

import services.notification_service as notification_service


def _stub_direct_senders(monkeypatch):
    """Replace the real provider calls so the contract can be tested offline."""
    monkeypatch.setattr(
        notification_service,
        "_smtp_send",
        lambda to, subject, message: {"success": True, "status": "sent", "provider": "smtp"},
    )
    monkeypatch.setattr(
        notification_service,
        "send_sms",
        lambda to, message, subject="x": {"success": True, "status": "sent", "provider": "hellosms"},
    )
    notification_service._direct_cooldowns.clear()


def test_direct_send_email_success(monkeypatch):
    _stub_direct_senders(monkeypatch)
    client = create_notification_app().test_client()

    response = client.post(
        "/api/notification/send",
        json={"channel": "email", "to": "reader@example.com", "message": "Hello!", "subject": "Hi"},
    )
    data = response.get_json()

    assert response.status_code == 200
    assert data == {"success": True, "channel": "email"}
    # the response must never reveal the internal provider.
    assert "provider" not in data


def test_direct_send_normalizes_channel(monkeypatch):
    _stub_direct_senders(monkeypatch)
    client = create_notification_app().test_client()

    response = client.post(
        "/api/notification/send",
        json={"channel": "SMS", "to": "+46701234567", "message": "Hello!"},
    )

    assert response.status_code == 200
    assert response.get_json() == {"success": True, "channel": "sms"}


def test_direct_send_invalid_type(monkeypatch):
    _stub_direct_senders(monkeypatch)
    client = create_notification_app().test_client()

    response = client.post(
        "/api/notification/send",
        json={"channel": "mail", "to": "reader@example.com", "message": "Hi"},
    )

    assert response.status_code == 400
    assert response.get_json() == {"success": False, "error": "invalid_type"}


def test_direct_send_invalid_recipient(monkeypatch):
    _stub_direct_senders(monkeypatch)
    client = create_notification_app().test_client()

    bad_email = client.post(
        "/api/notification/send",
        json={"channel": "email", "to": "not-an-email", "message": "Hi"},
    )
    bad_phone = client.post(
        "/api/notification/send",
        json={"channel": "sms", "to": "0701234567", "message": "Hi"},
    )

    assert bad_email.status_code == 400
    assert bad_email.get_json()["error"] == "invalid_recipient"
    assert bad_phone.status_code == 400
    assert bad_phone.get_json()["error"] == "invalid_recipient"


def test_direct_send_cooldown_returns_429(monkeypatch):
    _stub_direct_senders(monkeypatch)
    client = create_notification_app().test_client()

    payload = {
        "channel": "email",
        "to": "reader@example.com",
        "message": "Hi",
        "user_id": "u1",
        "site_id": "site_1",
    }

    first = client.post("/api/notification/send", json=payload)
    second = client.post("/api/notification/send", json=payload)

    assert first.status_code == 200
    assert second.status_code == 429
    assert second.get_json() == {"success": False, "error": "cooldown"}


def test_direct_send_server_error_returns_500(monkeypatch):
    _stub_direct_senders(monkeypatch)
    monkeypatch.setattr(
        notification_service,
        "_smtp_send",
        lambda to, subject, message: {"success": False, "status": "failed", "error": "SMTP settings are missing"},
    )
    client = create_notification_app().test_client()

    response = client.post(
        "/api/notification/send",
        json={"channel": "email", "to": "reader@example.com", "message": "Hi"},
    )

    assert response.status_code == 500
    assert response.get_json() == {"success": False, "error": "server_error"}
