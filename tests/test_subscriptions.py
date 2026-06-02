import time

from bankid.bankid_service import BANKID_SESSION_KEY
from app import create_app
from models.database import db, NotificationLog, Subscription


IDENTITY_DIGEST = "identity-digest-test"


def authorize(client, identity_digest=IDENTITY_DIGEST):
    with client.session_transaction() as flask_session:
        flask_session[BANKID_SESSION_KEY] = {
            "order_ref": "order-test-123",
            "personal_number_digest": identity_digest,
            "verified": True,
            "verified_at": time.time(),
        }


def create_test_subscription(active=True, identity_digest=IDENTITY_DIGEST):
    subscription = Subscription(
        display_name="Test Reader",
        email="test@example.com",
        phone="+46701234567",
        bankid_identity_digest=identity_digest,
        active=active,
        stripe_payment_status="paid" if active else "pending",
        muted_site_ids="",
        visited_site_ids="",
    )

    db.session.add(subscription)
    db.session.commit()

    return subscription


def test_get_subscription_found():
    app = create_app(testing=True)

    with app.app_context():
        subscription = create_test_subscription(active=True)
        client = app.test_client()
        authorize(client)

        response = client.get(f"/api/subscriptions/{subscription.id}")
        data = response.get_json()

        assert response.status_code == 200
        assert data["success"] is True
        assert data["subscription"]["email"] == "test@example.com"


def test_cancel_subscription():
    app = create_app(testing=True)

    with app.app_context():
        subscription = create_test_subscription(active=True)
        client = app.test_client()
        authorize(client)

        response = client.post(f"/api/subscriptions/{subscription.id}/cancel")
        data = response.get_json()

        assert response.status_code == 200
        assert data["success"] is True
        assert data["subscription"]["active"] is False


def test_mute_site_for_subscription():
    app = create_app(testing=True)

    with app.app_context():
        subscription = create_test_subscription(active=True)
        client = app.test_client()
        authorize(client)

        response = client.post(
            f"/api/subscriptions/{subscription.id}/mute-site",
            json={"site_id": "naval-port-of-karlskrona"},
        )
        data = response.get_json()

        assert response.status_code == 200
        assert data["success"] is True
        assert "naval-port-of-karlskrona" in data["subscription"]["muted_site_ids"]


def test_subscription_details_require_bankid():
    app = create_app(testing=True)

    with app.app_context():
        subscription = create_test_subscription(active=True)
        client = app.test_client()
        response = client.get(f"/api/subscriptions/{subscription.id}")

    assert response.status_code == 401
    assert response.get_json()["requires_bankid"] is True


def test_subscription_rejects_another_bankid_identity():
    app = create_app(testing=True)

    with app.app_context():
        subscription = create_test_subscription(active=True)
        client = app.test_client()
        authorize(client, identity_digest="another-identity")
        response = client.get(f"/api/subscriptions/{subscription.id}")

    assert response.status_code == 403
    assert "does not match" in response.get_json()["error"]


def test_update_account_and_add_visited_site():
    app = create_app(testing=True)

    with app.app_context():
        subscription = create_test_subscription(active=True)
        client = app.test_client()
        authorize(client)

        update_response = client.patch(
            f"/api/subscriptions/{subscription.id}",
            json={
                "display_name": "Updated Reader",
                "email": "updated@example.com",
                "phone": "+46709999999",
            },
        )
        visited_response = client.post(
            f"/api/subscriptions/{subscription.id}/visited-sites",
            json={
                "site_id": "558",
                "mute_notifications": True,
            },
        )

    assert update_response.status_code == 200
    assert update_response.get_json()["subscription"]["display_name"] == "Updated Reader"
    assert visited_response.status_code == 200
    assert "558" in visited_response.get_json()["subscription"]["visited_site_ids"]
    assert "558" in visited_response.get_json()["subscription"]["muted_site_ids"]


def test_delete_account_removes_subscription_and_logs():
    app = create_app(testing=True)

    with app.app_context():
        subscription = create_test_subscription(active=True)
        db.session.add(NotificationLog(
            subscription_id=subscription.id,
            site_id="558",
            channel="email",
            status="sent",
        ))
        db.session.commit()
        subscription_id = subscription.id
        client = app.test_client()
        authorize(client)

        response = client.delete(f"/api/subscriptions/{subscription_id}")

        assert response.status_code == 200
        assert db.session.get(Subscription, subscription_id) is None
        assert NotificationLog.query.filter_by(subscription_id=subscription_id).count() == 0
