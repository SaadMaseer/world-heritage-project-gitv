from bankid.bankid_service import BANKID_SESSION_KEY
from app import create_app
import requests


def test_bankid_auth_and_collect_store_short_lived_verification(monkeypatch):
    app = create_app(testing=True)
    requests = []

    def fake_bankid_request(endpoint, payload):
        requests.append((endpoint, payload))

        if endpoint == "auth":
            return {
                "orderRef": "order-test-123",
                "autoStartToken": "auto-start-test",
            }

        return {
            "orderRef": "order-test-123",
            "status": "complete",
            "completionData": {
                "user": {
                    "personalNumber": "199001011234",
                },
            },
        }

    monkeypatch.setattr("bankid.bankid_service.bankid_request", fake_bankid_request)
    client = app.test_client()

    auth_response = client.post("/bankid/auth", json={
        "personalNumber": "19900101-1234",
    })
    auth_data = auth_response.get_json()

    assert auth_response.status_code == 200
    assert auth_data["success"] is True
    assert auth_data["orderRef"] == "order-test-123"
    assert requests[0] == ("auth", {
        "endUserIp": "127.0.0.1",
    })

    collect_response = client.post("/bankid/collect", json={
        "orderRef": "order-test-123",
    })
    collect_data = collect_response.get_json()

    assert collect_response.status_code == 200
    assert collect_data["status"] == "complete"

    with client.session_transaction() as flask_session:
        verification = flask_session[BANKID_SESSION_KEY]

        assert verification["verified"] is True
        assert "personalNumber" not in str(verification)
        assert "199001011234" not in str(verification)


def test_bankid_auth_rejects_invalid_personal_number():
    app = create_app(testing=True)
    client = app.test_client()

    response = client.post("/bankid/auth", json={
        "personalNumber": "1234",
    })

    assert response.status_code == 400
    assert response.get_json()["success"] is False


def test_bankid_auth_reports_empty_certificate_file(tmp_path):
    app = create_app(testing=True)
    empty_certificate = tmp_path / "rp_cert.pem"
    empty_certificate.write_text("", encoding="ascii")
    app.config["BANKID_CERT_PATH"] = str(empty_certificate)
    client = app.test_client()

    response = client.post("/bankid/auth", json={
        "personalNumber": "199001011234",
    })
    data = response.get_json()

    assert response.status_code == 502
    assert data["success"] is False
    assert "empty" in data["error"]


def test_bankid_auth_reports_tls_inspection_hint(monkeypatch):
    app = create_app(testing=True)

    def fail_tls(*args, **kwargs):
        raise requests.exceptions.SSLError("unable to verify the first certificate")

    monkeypatch.setattr("bankid.bankid_service.requests.post", fail_tls)
    client = app.test_client()

    response = client.post("/bankid/auth", json={
        "personalNumber": "199001011234",
    })
    data = response.get_json()

    assert response.status_code == 502
    assert data["success"] is False
    assert "HTTPS/TLS inspection" in data["error"]
    assert "appapi2.test.bankid.com" in data["error"]
    assert "Do not add" in data["error"]


def test_bankid_collect_rejects_another_personal_number(monkeypatch):
    app = create_app(testing=True)

    def fake_bankid_request(endpoint, payload):
        if endpoint == "auth":
            return {
                "orderRef": "order-test-123",
                "autoStartToken": "auto-start-test",
            }

        return {
            "orderRef": "order-test-123",
            "status": "complete",
            "completionData": {
                "user": {
                    "personalNumber": "199001019999",
                },
            },
        }

    monkeypatch.setattr("bankid.bankid_service.bankid_request", fake_bankid_request)
    client = app.test_client()

    client.post("/bankid/auth", json={
        "personalNumber": "199001011234",
    })
    response = client.post("/bankid/collect", json={
        "orderRef": "order-test-123",
    })

    assert response.status_code == 400
    assert "does not match" in response.get_json()["error"]

    with client.session_transaction() as flask_session:
        assert BANKID_SESSION_KEY not in flask_session
