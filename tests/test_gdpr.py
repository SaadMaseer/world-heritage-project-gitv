from app import create_app


def test_gdpr_preview():
    app = create_app()
    client = app.test_client()

    response = client.get("/api/gdpr/preview")
    data = response.get_json()

    assert response.status_code == 200
    assert data["success"] is True
    assert "count" in data
    assert "subscriptions" in data


def test_gdpr_preview_rejects_invalid_days_old():
    #app = create_app()
    app = create_app(testing=True)
    client = app.test_client()

    response = client.get("/api/gdpr/preview?days_old=abc")
    data = response.get_json()

    assert response.status_code == 400
    assert data["success"] is False