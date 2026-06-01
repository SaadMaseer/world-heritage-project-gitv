from app import create_app
from services.site_service import _is_stale_unesco_cache, _normalise_unesco_record
from services.unesco_cache_service import _is_stale_site_cache


def test_health_check():
    #app = create_app()
    app = create_app(testing=True)
    client = app.test_client()

    response = client.get("/api/health")
    data = response.get_json()

    assert response.status_code == 200
    assert data["status"] == "ok"


def test_nearby_site_requires_coordinates():
    app = create_app()
    client = app.test_client()

    response = client.get("/api/sites/nearby")
    data = response.get_json()

    assert response.status_code == 400
    assert data["success"] is False
    assert "lat and lon" in data["error"]


def test_nearby_site_returns_site():
    app = create_app()
    client = app.test_client()

    response = client.get("/api/sites/nearby?lat=56.1612&lon=15.5869")
    data = response.get_json()

    assert response.status_code == 200
    assert data["success"] is True
    assert "site" in data
    assert "name" in data["site"]
    assert "distance_km" in data["site"]
    assert data["site"]["image_url"]


def test_current_unesco_schema_provides_image_and_official_url():
    record = {
        "name_en": "Minaret and Archaeological Remains of Jam",
        "short_description_en": "Official UNESCO description.",
        "date_inscribed": "2002",
        "category": "Cultural",
        "states_names": ["Afghanistan"],
        "region": "Asia and the Pacific",
        "main_image_url": "https://whc.unesco.org/document/119616",
        "images_urls": "https://whc.unesco.org/document/119616, https://whc.unesco.org/document/109163",
        "id_no": "211",
        "coordinates": {
            "lon": 64.5158888889,
            "lat": 34.3964166667,
        },
        "criteria_txt": "(ii)(iii)(iv)",
    }

    site = _normalise_unesco_record(record)

    assert site["id"] == "211"
    assert site["image_url"] == "https://whc.unesco.org/document/119616"
    assert site["unesco_url"] == "https://whc.unesco.org/en/list/211"
    assert site["country"] == "Afghanistan"
    assert site["criteria"] == "(ii)(iii)(iv)"
    assert site["latitude"] == 34.3964166667
    assert site["longitude"] == 64.5158888889


def test_unesco_image_url_can_fall_back_to_gallery_field():
    record = {
        "name_en": "Example Site",
        "short_description_en": "Official UNESCO description.",
        "id_no": "999",
        "coordinates": {
            "lon": 12.0,
            "lat": 56.0,
        },
        "images_urls": "https://whc.unesco.org/document/1, https://whc.unesco.org/document/2",
    }

    site = _normalise_unesco_record(record)

    assert site["image_url"] == "https://whc.unesco.org/document/1"


def test_old_unesco_caches_without_images_are_ignored():
    stale_sites = [
        {
            "id": "old-slug",
            "name": "Old cache shape",
            "image_url": "",
            "unesco_url": "",
        }
    ]

    current_sites = [
        {
            "id": "211",
            "name": "Current cache shape",
            "image_url": "https://whc.unesco.org/document/119616",
            "unesco_url": "https://whc.unesco.org/en/list/211",
        }
    ]

    assert _is_stale_unesco_cache(stale_sites) is True
    assert _is_stale_unesco_cache(current_sites) is False
    assert _is_stale_site_cache({
        "source": "unesco_datahub",
        "image_url": "",
        "unesco_url": "",
    }) is True
