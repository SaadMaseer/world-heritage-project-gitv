from app import create_app


def test_supported_languages():
    app = create_app()
    client = app.test_client()

    response = client.get("/api/translation/languages")
    data = response.get_json()

    assert response.status_code == 200
    assert data["success"] is True
    assert "en" in data["languages"]
    assert "sv" in data["languages"]


def test_translate_text_endpoint():
   # app = create_app()
    app = create_app(testing=True)
    client = app.test_client()

    response = client.post(
        "/api/translation/text",
        json={
            "text": "World Heritage",
            "target_language": "en",
        },
    )

    data = response.get_json()

    assert response.status_code == 200
    assert data["success"] is True
    assert data["translated"] == "World Heritage"