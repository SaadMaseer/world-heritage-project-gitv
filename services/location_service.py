import requests


def get_client_ip(request):
    # this tries common proxy headers first, then falls back to Flask remote_addr.
    forwarded_for = request.headers.get("X-Forwarded-For", "")

    if forwarded_for:
        return forwarded_for.split(",")[0].strip()

    real_ip = request.headers.get("X-Real-IP", "")

    if real_ip:
        return real_ip.strip()

    return request.remote_addr


def get_location_from_ip(ip_address=None):
    # this is an approximate fallback, not precise tracking.
    # for GDPR minimization, the app returns the location but does not store the IP.
    try:
        if ip_address and ip_address not in ["127.0.0.1", "::1", "localhost"]:
            url = f"https://ipapi.co/{ip_address}/json/"
        else:
            url = "https://ipapi.co/json/"

        response = requests.get(
            url,
            timeout=8,
            headers={"User-Agent": "WorldHeritageProject/1.0"}
        )
        response.raise_for_status()

        data = response.json()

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