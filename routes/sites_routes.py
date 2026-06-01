import mimetypes
import re
from pathlib import Path
from urllib.parse import urlparse

import requests
from flask import Blueprint, current_app, jsonify, request, send_from_directory

from services.site_service import get_all_sites, get_site_by_id, find_nearest_site
from services.translation_service import translate_list, translate_payload
from services.unesco_cache_service import get_cached_or_fetch_site


sites_bp = Blueprint("sites", __name__)

IMAGE_REQUEST_HEADERS = {
    "User-Agent": "Mozilla/5.0 WorldHeritageProject/1.0"
}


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


def _safe_image_filename(site_id, image_url):
    """create a safe local image filename for a UNESCO site image"""
    safe_site_id = re.sub(r"[^a-zA-Z0-9_-]", "_", str(site_id or "site")).strip("_")
    safe_site_id = safe_site_id or "site"

    parsed_url = urlparse(image_url)
    original_name = Path(parsed_url.path).name
    extension = Path(original_name).suffix.lower()

    if extension not in [".jpg", ".jpeg", ".png", ".webp", ".gif"]:
        extension = ".jpg"

    return f"{safe_site_id}{extension}"


def _image_cache_dir():
    """return the local folder used for cached site images"""
    cache_dir = Path(current_app.root_path) / "data" / "cache" / "site_images"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir


@sites_bp.post("/cache-image")
def cache_site_image():
    """download a real remote image once and reuse it locally next time"""
    data = request.get_json(silent=True) or {}

    site_id = data.get("site_id")
    image_url = data.get("image_url")

    if not site_id or not image_url:
        return jsonify({
            "success": False,
            "error": "site_id and image_url are required"
        }), 400

    if not isinstance(image_url, str) or not image_url.startswith(("http://", "https://")):
        return jsonify({
            "success": True,
            "local_image_url": image_url,
            "cached": False
        })

    cache_dir = _image_cache_dir()
    filename = _safe_image_filename(site_id, image_url)
    file_path = cache_dir / filename

    if file_path.exists() and file_path.stat().st_size > 0:
        return jsonify({
            "success": True,
            "local_image_url": f"/api/sites/cached-image/{filename}",
            "cached": True
        })

    try:
        response = requests.get(
            image_url,
            timeout=10,
            stream=True,
            headers=IMAGE_REQUEST_HEADERS
        )
        response.raise_for_status()

        content_type = response.headers.get("Content-Type", "")

        if not content_type.startswith("image/"):
            return jsonify({
                "success": False,
                "error": "The URL did not return an image"
            }), 400

        max_bytes = 5 * 1024 * 1024
        downloaded = 0

        with file_path.open("wb") as image_file:
            for chunk in response.iter_content(chunk_size=8192):
                if not chunk:
                    continue

                downloaded += len(chunk)

                if downloaded > max_bytes:
                    file_path.unlink(missing_ok=True)
                    return jsonify({
                        "success": False,
                        "error": "Image is larger than the 5 MB cache limit"
                    }), 400

                image_file.write(chunk)

        return jsonify({
            "success": True,
            "local_image_url": f"/api/sites/cached-image/{filename}",
            "cached": True
        })

    except requests.RequestException as error:
        return jsonify({
            "success": False,
            "error": str(error)
        }), 502


@sites_bp.get("/cached-image/<path:filename>")
def serve_cached_site_image(filename):
    """serve a cached UNESCO image from the local project cache"""
    cache_dir = _image_cache_dir()
    guessed_type, _ = mimetypes.guess_type(filename)

    response = send_from_directory(
        cache_dir,
        filename,
        mimetype=guessed_type or "image/jpeg"
    )
    response.headers["Cache-Control"] = "public, max-age=604800"

    return response
