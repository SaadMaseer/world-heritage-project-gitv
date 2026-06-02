from ipaddress import ip_address

import requests

from services.windows_tls_service import (
    WindowsTrustTlsAdapter,
    build_windows_ca_bundle,
)


IPAPI_ORIGIN = "https://ipapi.co/"
LOCATION_WINDOWS_CA_BUNDLE = "location-windows-ca-bundle.pem"


def get_client_ip(request):
    # this tries common proxy headers first, then falls back to Flask remote_addr.
    forwarded_for = request.headers.get("X-Forwarded-For", "")

    if forwarded_for:
        return forwarded_for.split(",")[0].strip()

    real_ip = request.headers.get("X-Real-IP", "")

    if real_ip:
        return real_ip.strip()

    return request.remote_addr


def normalize_public_ip(ip_value):
    try:
        parsed_ip = ip_address(str(ip_value or "").strip())
    except ValueError:
        return None

    if not parsed_ip.is_global:
        return None

    return parsed_ip.compressed


def get_with_windows_trust(url, **kwargs):
    ca_bundle = build_windows_ca_bundle(LOCATION_WINDOWS_CA_BUNDLE)

    if not ca_bundle:
        raise requests.exceptions.SSLError(
            "Windows trust store is not available for the IP location fallback."
        )

    session = requests.Session()
    session.mount(IPAPI_ORIGIN, WindowsTrustTlsAdapter(ca_bundle))
    return session.get(url, **kwargs)


def request_ip_location(url):
    request_kwargs = {
        "timeout": 8,
        "headers": {"User-Agent": "WorldHeritageProject/1.0"},
    }

    try:
        return requests.get(url, **request_kwargs)
    except requests.exceptions.SSLError:
        return get_with_windows_trust(url, **request_kwargs)


def get_location_from_ip(ip_address=None):
    # this is an approximate fallback, not precise tracking.
    # for GDPR minimization, the app returns the location but does not store the IP.
    try:
        public_ip = normalize_public_ip(ip_address)

        if public_ip:
            url = f"{IPAPI_ORIGIN}{public_ip}/json/"
            lookup_mode = "client_ip"
        else:
            url = f"{IPAPI_ORIGIN}json/"
            lookup_mode = "public_egress_ip"

        response = request_ip_location(url)
        response.raise_for_status()

        data = response.json()

        if data.get("error"):
            return {
                "success": False,
                "error": data.get("reason") or "IP location provider returned an error"
            }

        latitude = data.get("latitude")
        longitude = data.get("longitude")

        if latitude is None or longitude is None:
            return {
                "success": False,
                "error": "IP location did not return coordinates"
            }

        return {
            "success": True,
            "source": "ip",
            "lookup_mode": lookup_mode,
            "city": data.get("city"),
            "region": data.get("region"),
            "country": data.get("country_name"),
            "latitude": float(latitude),
            "longitude": float(longitude),
        }

    except Exception as error:
        return {
            "success": False,
            "error": str(error)
        }
