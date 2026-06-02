from pathlib import Path

import requests

from app import create_app
from services import location_service


class FakeLocationResponse:
    def raise_for_status(self):
        pass

    def json(self):
        return {
            "city": "Stockholm",
            "region": "Stockholm",
            "country_name": "Sweden",
            "latitude": 59.3293,
            "longitude": 18.0686,
        }


def test_location_retries_tls_error_with_windows_trust(monkeypatch):
    windows_calls = []

    def fail_tls(*args, **kwargs):
        raise requests.exceptions.SSLError("TLS inspection")

    monkeypatch.setattr(location_service.requests, "get", fail_tls)
    monkeypatch.setattr(
        location_service,
        "get_with_windows_trust",
        lambda url, **kwargs: windows_calls.append(url) or FakeLocationResponse(),
    )

    result = location_service.get_location_from_ip("8.8.8.8")

    assert result["success"] is True
    assert result["lookup_mode"] == "client_ip"
    assert windows_calls == ["https://ipapi.co/8.8.8.8/json/"]


def test_location_uses_public_egress_lookup_for_private_ip(monkeypatch):
    urls = []

    monkeypatch.setattr(
        location_service.requests,
        "get",
        lambda url, **kwargs: urls.append(url) or FakeLocationResponse(),
    )

    result = location_service.get_location_from_ip("127.0.0.1")

    assert result["success"] is True
    assert result["lookup_mode"] == "public_egress_ip"
    assert urls == ["https://ipapi.co/json/"]


def test_location_endpoint_is_not_cached(monkeypatch):
    app = create_app(testing=True)
    monkeypatch.setattr(
        "routes.location_routes.get_location_from_ip",
        lambda ip: {
            "success": True,
            "source": "ip",
            "lookup_mode": "public_egress_ip",
            "city": "Stockholm",
            "country": "Sweden",
            "latitude": 59.3293,
            "longitude": 18.0686,
        },
    )

    response = app.test_client().get("/api/location/ip")

    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"


def test_frontend_prefers_ip_location_for_vpn_discovery():
    main_script = Path("frontend/js/main.js").read_text(encoding="utf-8")
    resolve_start = main_script.index("async function resolveUserLocation()")
    fetch_start = main_script.index("async function fetchNearestSite()")
    resolve_body = main_script[resolve_start:fetch_start]

    assert resolve_body.index("await getIpLocation()") < resolve_body.index(
        "await getBrowserLocation()"
    )
    assert "userLocation = await resolveUserLocation();" in main_script
