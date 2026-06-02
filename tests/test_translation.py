from app import create_app
from services import translation_service
import requests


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


def test_translate_payload_deduplicates_and_caches_provider_calls(monkeypatch):
    calls = []

    class FakeTranslator:
        def __init__(self, source, target):
            self.target = target

        def translate(self, text):
            calls.append((text, self.target))
            return f"{text}-{self.target}"

    monkeypatch.setattr(translation_service, "GoogleTranslator", FakeTranslator)
    translation_service._translate_text_cached.cache_clear()

    payload = {
        "title": "World Heritage",
        "items": [
            {"name": "World Heritage", "id": "technical-id"},
            {"name": "Nearby discovery"},
        ],
    }

    first = translation_service.translate_payload(payload, "sv")
    second = translation_service.translate_payload(payload, "sv")

    assert first["title"] == "World Heritage-sv"
    assert first["items"][0]["id"] == "technical-id"
    assert second == first
    assert sorted(calls) == [
        ("Nearby discovery", "sv"),
        ("World Heritage", "sv"),
    ]
    translation_service._translate_text_cached.cache_clear()


def test_translate_payload_endpoint_accepts_ui_text_pack(monkeypatch):
    app = create_app(testing=True)
    client = app.test_client()

    monkeypatch.setattr(
        "routes.translation_routes.translate_payload",
        lambda payload, target_language: {
            key: f"{value}-{target_language}"
            for key, value in payload.items()
        },
    )

    response = client.post(
        "/api/translation/payload",
        json={
            "payload": {
                "title": "World Heritage",
                "button": "Read more",
            },
            "target_language": "sv",
        },
    )

    assert response.status_code == 200
    assert response.get_json()["translated"] == {
        "title": "World Heritage-sv",
        "button": "Read more-sv",
    }


def test_translate_text_retries_tls_error_with_windows_trust(monkeypatch):
    class FailingTranslator:
        def __init__(self, source, target):
            pass

        def translate(self, text):
            raise requests.exceptions.SSLError("TLS inspection")

    monkeypatch.setattr(translation_service, "GoogleTranslator", FailingTranslator)
    monkeypatch.setattr(
        translation_service,
        "_translate_with_windows_trust",
        lambda text, target_language: f"{text}-{target_language}-windows",
    )
    translation_service._translate_text_cached.cache_clear()

    assert translation_service.translate_text("World Heritage", "sv") == (
        "World Heritage-sv-windows"
    )

    translation_service._translate_text_cached.cache_clear()
