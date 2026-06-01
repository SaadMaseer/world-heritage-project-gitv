from app import create_app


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