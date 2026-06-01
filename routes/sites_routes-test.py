from flask import Blueprint, jsonify, request

from services.site_service import get_all_sites, get_site_by_id, find_nearest_site
from services.translation_service import translate_list, translate_payload
from services.unesco_cache_service import get_cached_or_fetch_site


sites_bp = Blueprint("sites", __name__)


@sites_bp.get("/")
def list_sites():
    language = request.args.get("lang", "en").lower()
    refresh = request.args.get("refresh", "false").lower() == "true"

    sites = get_all_sites(refresh=refresh)

    if language != "en":
        sites = translate_list(sites, language)

    return jsonify({
        "success": True,
        "count": len(sites),
        "language": language,
        "sites": sites
    })


@sites_bp.get("/<site_id>")
def site_details(site_id):
    language = request.args.get("lang", "en").lower()
    refresh = request.args.get("refresh", "false").lower() == "true"

    result = get_cached_or_fetch_site(
        site_id=site_id,
        language=language,
        refresh=refresh
    )

    status_code = 200 if result.get("success") else 404
    return jsonify(result), status_code


@sites_bp.get("/nearby")
def nearby_site():
    latitude = request.args.get("lat")
    longitude = request.args.get("lon")
    language = request.args.get("lang", "en").lower()

    if latitude is None or longitude is None:
        return jsonify({
            "success": False,
            "error": "Missing required query parameters: lat and lon"
        }), 400

    try:
        latitude = float(latitude)
        longitude = float(longitude)
    except ValueError:
        return jsonify({
            "success": False,
            "error": "lat and lon must be valid numbers"
        }), 400

    nearest = find_nearest_site(latitude, longitude)

    if not nearest:
        return jsonify({
            "success": False,
            "error": "No heritage sites available"
        }), 404

    if language != "en":
        nearest = translate_payload(nearest, language)

    return jsonify({
        "success": True,
        "language": language,
        "site": nearest
    })