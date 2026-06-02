from app import create_app
from models.database import db, Subscription


def test_ai_requires_question():
    app = create_app()
    client = app.test_client()

    response = client.post(
        "/api/ai/ask",
        json={
            "site_id": "naval-port-of-karlskrona",
            "language": "en",
        },
    )

    data = response.get_json()

    assert response.status_code == 400
    assert data["success"] is False
    assert "question" in data["error"]


def test_ai_requires_site_id():
   # app = create_app()
    app = create_app(testing=True)
    client = app.test_client()

    response = client.post(
        "/api/ai/ask",
        json={
            "question": "Why is this place important?",
            "language": "en",
        },
    )

    data = response.get_json()

    assert response.status_code == 400
    assert data["success"] is False
    assert "site_id" in data["error"]


def test_ai_requires_active_premium_subscription():
    app = create_app(testing=True)
    client = app.test_client()

    response = client.post(
        "/api/ai/ask",
        json={
            "site_id": "558",
            "question": "Why is this place important?",
            "language": "en",
        },
    )

    assert response.status_code == 403
    assert response.get_json()["requires_subscription"] is True


def test_ai_allows_active_premium_subscription(monkeypatch):
    app = create_app(testing=True)

    with app.app_context():
        subscription = Subscription(
            email="reader@example.com",
            phone="+46701234567",
            active=True,
        )
        db.session.add(subscription)
        db.session.commit()
        client = app.test_client()

        monkeypatch.setattr(
            "routes.ai_routes.ask_site_question",
            lambda **kwargs: {
                "success": True,
                "answer": "Premium answer",
                "source": "test",
            },
        )

        response = client.post(
            "/api/ai/ask",
            json={
                "subscription_id": subscription.id,
                "site_id": "558",
                "question": "Why is this place important?",
                "language": "en",
            },
        )

    assert response.status_code == 200
    assert response.get_json()["answer"] == "Premium answer"
