from app import create_app
from models.database import db, Subscription


def create_test_subscription(active=True):
    subscription = Subscription(
        email="test@example.com",
        active=active,
        stripe_payment_status="paid" if active else "pending",
        muted_site_ids="",
    )

    db.session.add(subscription)
    db.session.commit()

    return subscription


def test_get_subscription_found():
   # app = create_app()
    app = create_app(testing=True)

    with app.app_context():
        subscription = create_test_subscription(active=True)
        client = app.test_client()

        response = client.get(f"/api/subscriptions/{subscription.id}")
        data = response.get_json()

        assert response.status_code == 200
        assert data["success"] is True
        assert data["subscription"]["email"] == "test@example.com"


def test_cancel_subscription():
    app = create_app()

    with app.app_context():
        subscription = create_test_subscription(active=True)
        client = app.test_client()

        response = client.post(f"/api/subscriptions/{subscription.id}/cancel")
        data = response.get_json()

        assert response.status_code == 200
        assert data["success"] is True
        assert data["subscription"]["active"] is False


def test_mute_site_for_subscription():
    app = create_app()

    with app.app_context():
        subscription = create_test_subscription(active=True)
        client = app.test_client()

        response = client.post(
            f"/api/subscriptions/{subscription.id}/mute-site",
            json={"site_id": "naval-port-of-karlskrona"},
        )
        data = response.get_json()

        assert response.status_code == 200
        assert data["success"] is True
        assert "naval-port-of-karlskrona" in data["subscription"]["muted_site_ids"]