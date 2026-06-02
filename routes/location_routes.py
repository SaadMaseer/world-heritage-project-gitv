from flask import Blueprint, jsonify, request

from services.location_service import get_client_ip, get_location_from_ip


location_bp = Blueprint("location", __name__)


@location_bp.get("/ip")
def ip_location():
    client_ip = get_client_ip(request)
    result = get_location_from_ip(client_ip)

    status_code = 200 if result.get("success") else 400
    response = jsonify(result)
    response.headers["Cache-Control"] = "no-store"
    return response, status_code
