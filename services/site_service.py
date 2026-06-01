import json
import math
import re
from pathlib import Path

import requests


LOCAL_DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "sites.json"
CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "cache" / "unesco"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

UNESCO_ALL_SITES_CACHE = CACHE_DIR / "unesco_world_heritage_sites.json"

UNESCO_API_URL = (
    "https://data.unesco.org/api/explore/v2.1/catalog/datasets/"
    "whc001/records"
)

REQUEST_HEADERS = {
    "User-Agent": "Mozilla/5.0 WorldHeritageProject/1.0 student project"
}

URL_PATTERN = re.compile(r"https?://[^\s,]+")


def _safe_text(value):
    if value is None:
        return ""

    if isinstance(value, list):
        return ", ".join(str(item) for item in value)

    return str(value).strip()


def _first_existing(fields, possible_names, default=None):
    for name in possible_names:
        if name not in fields:
            continue

        value = fields.get(name)

        if value is None or value == []:
            continue

        if isinstance(value, str) and not value.strip():
            continue

        return value

    return default


def _first_url(value):
    if value is None:
        return ""

    if isinstance(value, dict):
        return _first_url(
            _first_existing(
                value,
                ["url", "href", "src", "image_url", "main_image_url", "media_url"],
                default="",
            )
        )

    if isinstance(value, list):
        for item in value:
            url = _first_url(item)

            if url:
                return url

        return ""

    match = URL_PATTERN.search(str(value))
    return match.group(0).strip() if match else ""


def _extract_image_url(fields):
    for name in [
        "main_image_url",
        "image_url",
        "image",
        "thumbnail",
        "thumbnail_url",
        "media_url",
        "images_urls",
        "image_urls",
        "images",
        "photos",
    ]:
        url = _first_url(fields.get(name))

        if url:
            return url

    return ""


def _extract_coordinates(fields):
    # UNESCO/OpenDataSoft datasets can expose coordinates in slightly different shapes.
    geo_value = _first_existing(
        fields,
        [
            "coordinates",
            "geo_point_2d",
            "geolocation",
            "location",
            "geo_shape",
        ],
    )

    if isinstance(geo_value, dict):
        if "lat" in geo_value and "lon" in geo_value:
            return float(geo_value["lat"]), float(geo_value["lon"])

        if "latitude" in geo_value and "longitude" in geo_value:
            return float(geo_value["latitude"]), float(geo_value["longitude"])

    if isinstance(geo_value, list) and len(geo_value) >= 2:
        return float(geo_value[0]), float(geo_value[1])

    latitude = _first_existing(
        fields,
        ["latitude", "lat", "y", "coord_y", "location_latitude"]
    )
    longitude = _first_existing(
        fields,
        ["longitude", "lon", "lng", "x", "coord_x", "location_longitude"]
    )

    if latitude is None or longitude is None:
        return None, None

    return float(latitude), float(longitude)


def _normalise_unesco_record(record):
    fields = record.get("record", {}).get("fields") or record.get("fields") or record

    latitude, longitude = _extract_coordinates(fields)

    if latitude is None or longitude is None:
        return None

    site_id = _first_existing(
        fields,
        ["id_no", "id_number", "unique_number", "site_id", "whc_site_id", "id"],
        default=record.get("id", ""),
    )

    name = _first_existing(
        fields,
        ["name_en", "name", "site", "property_name", "short_name", "title_en"],
        default="Unnamed World Heritage Site",
    )

    description = _first_existing(
        fields,
        [
            "short_description_en",
            "short_description",
            "description_en",
            "description",
            "justification_en",
            "justification",
        ],
        default="Official UNESCO World Heritage site information."
    )

    country = _first_existing(
        fields,
        [
            "states_names",
            "states_name_en",
            "states_name",
            "country_en",
            "country",
            "state",
        ],
        default="",
    )

    region = _first_existing(
        fields,
        ["region_en", "region", "unesco_region"],
        default="",
    )

    category = _first_existing(
        fields,
        ["category", "category_short", "type"],
        default="",
    )

    date_inscribed = _first_existing(
        fields,
        ["date_inscribed", "inscription_date", "date_inscription", "year"],
        default="",
    )

    unesco_url = _first_existing(
        fields,
        ["http_url", "url", "unesco_url", "website"],
        default="",
    )

    if not unesco_url and site_id:
        unesco_url = f"https://whc.unesco.org/en/list/{site_id}"

    image_url = _extract_image_url(fields)

    criteria = _first_existing(
        fields,
        ["criteria_txt", "criteria", "cultural_criteria", "natural_criteria"],
        default="",
    )

    clean_id = str(site_id).strip() or str(name).lower().replace(" ", "-")

    return {
        "id": clean_id,
        "name": _safe_text(name),
        "country": _safe_text(country),
        "region": _safe_text(region),
        "category": _safe_text(category),
        "date_inscribed": _safe_text(date_inscribed),
        "latitude": latitude,
        "longitude": longitude,
        "image_url": _safe_text(image_url),
        "short_description": _safe_text(description),
        "full_description": _safe_text(description),
        "unesco_url": _safe_text(unesco_url),
        "criteria": _safe_text(criteria),
        "source": "unesco_datahub",
    }


def _load_local_seed_sites():
    if not LOCAL_DATA_FILE.exists():
        return []

    with open(LOCAL_DATA_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def _read_unesco_cache():
    if not UNESCO_ALL_SITES_CACHE.exists():
        return None

    with open(UNESCO_ALL_SITES_CACHE, "r", encoding="utf-8") as file:
        sites = json.load(file)

    if _is_stale_unesco_cache(sites):
        return None

    return sites


def _is_stale_unesco_cache(sites):
    if not isinstance(sites, list):
        return True

    if not sites:
        return True

    has_image = any(site.get("image_url") for site in sites if isinstance(site, dict))
    has_unesco_url = any(site.get("unesco_url") for site in sites if isinstance(site, dict))

    return not has_image and not has_unesco_url


def _write_unesco_cache(sites):
    with open(UNESCO_ALL_SITES_CACHE, "w", encoding="utf-8") as file:
        json.dump(sites, file, ensure_ascii=False, indent=2)


def fetch_all_unesco_sites(refresh=False):
    cached = None if refresh else _read_unesco_cache()

    if cached:
        return cached

    all_sites = []
    limit = 100
    offset = 0

    try:
        while True:
            response = requests.get(
                UNESCO_API_URL,
                params={
                    "limit": limit,
                    "offset": offset,
                },
                timeout=15,
                headers=REQUEST_HEADERS,
            )
            response.raise_for_status()

            payload = response.json()
            records = payload.get("results") or payload.get("records") or []

            if not records:
                break

            for record in records:
                site = _normalise_unesco_record(record)

                if site:
                    all_sites.append(site)

            if len(records) < limit:
                break

            offset += limit

        if all_sites:
            _write_unesco_cache(all_sites)
            return all_sites

    except Exception:
        pass

    # fallback keeps the app alive if UNESCO API is unreachable.
    return _load_local_seed_sites()


def get_all_sites(refresh=False):
    return fetch_all_unesco_sites(refresh=refresh)


def get_site_by_id(site_id):
    sites = get_all_sites()

    for site in sites:
        if str(site.get("id")) == str(site_id):
            return site

    # fallback: also allow old local IDs such as karlskrona, visby, laponia.
    for site in _load_local_seed_sites():
        if str(site.get("id")) == str(site_id):
            return site

    return None


def haversine_distance_km(lat1, lon1, lat2, lon2):
    earth_radius_km = 6371

    d_lat = math.radians(float(lat2) - float(lat1))
    d_lon = math.radians(float(lon2) - float(lon1))

    start_lat = math.radians(float(lat1))
    end_lat = math.radians(float(lat2))

    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(start_lat) * math.cos(end_lat) * math.sin(d_lon / 2) ** 2
    )

    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return earth_radius_km * c


def find_nearest_site(latitude, longitude):
    sites = get_all_sites()

    if not sites:
        return None

    nearest_site = None
    shortest_distance = None

    for site in sites:
        if site.get("latitude") is None or site.get("longitude") is None:
            continue

        try:
            distance = haversine_distance_km(
                float(latitude),
                float(longitude),
                float(site["latitude"]),
                float(site["longitude"]),
            )
        except Exception:
            continue

        site_with_distance = site.copy()
        site_with_distance["distance_km"] = round(distance, 2)

        if shortest_distance is None or distance < shortest_distance:
            shortest_distance = distance
            nearest_site = site_with_distance

    return nearest_site
