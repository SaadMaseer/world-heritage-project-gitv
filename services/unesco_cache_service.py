import json
from pathlib import Path

import requests
from bs4 import BeautifulSoup

from services.site_service import get_site_by_id
from services.translation_service import translate_payload


CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "cache" / "unesco"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
TRANSLATION_CACHE_VERSION = 2

REQUEST_HEADERS = {
    "User-Agent": "Mozilla/5.0 WorldHeritageProject/1.0 student project"
}


def _cache_file(site_id, language):
    safe_site_id = str(site_id).replace("/", "_").replace("\\", "_")
    return CACHE_DIR / f"{safe_site_id}_{language}.json"


def _read_cache(site_id, language):
    file_path = _cache_file(site_id, language)

    if not file_path.exists():
        return None

    with open(file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    if _is_stale_site_cache(data):
        return None

    return data


def _is_stale_site_cache(data):
    if not isinstance(data, dict):
        return True

    stale_unesco_data = (
        data.get("source") == "unesco_datahub"
        and not data.get("image_url")
        and not data.get("unesco_url")
    )
    stale_translation = (
        data.get("cache_language", "en") != "en"
        and data.get("translation_cache_version") != TRANSLATION_CACHE_VERSION
    )

    return stale_unesco_data or stale_translation


def _write_cache(site_id, language, data):
    file_path = _cache_file(site_id, language)

    with open(file_path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def _paragraph_matches_language(paragraph, language):
    if not paragraph:
        return False

    text = paragraph.strip()

    if language == "en":
        return bool(re.search(r"\b(the|and|of|for|with|this|site|its|is|are|as|un|in)\b", text, re.I))

    if language == "fr":
        return bool(re.search(r"\b(le|la|les|des|pour|avec|por|que|qui|une|un|est|dans|sur)\b", text, re.I))

    if language == "de":
        return bool(re.search(r"\b(der|die|das|und|für|mit|ist|eine|ein|als|zu|den)\b", text, re.I))

    if language == "es":
        return bool(re.search(r"\b(el|la|los|las|de|y|que|con|para|una|un|es|en)\b", text, re.I))

    if language == "it":
        return bool(re.search(r"\b(il|la|le|e|con|per|una|un|che|della|dei|in)\b", text, re.I))

    if language == "sv":
        return bool(re.search(r"\b(och|att|det|en|som|på|med|för|är|har|av)\b", text, re.I))

    if language == "pl":
        return bool(re.search(r"\b(i|w|z|na|się|że|dla|jest|po|do|który)\b", text, re.I))

    if language == "ar":
        return bool(re.search(r"[\u0600-\u06FF]", text))

    if language == "uk":
        return bool(re.search(r"[\u0400-\u04FF]", text))

    return False


def _filter_paragraphs_by_language(paragraphs, language):
    filtered = [p for p in paragraphs if _paragraph_matches_language(p, language)]

    return filtered if filtered else paragraphs


def fetch_unesco_page(site, language="en"):
    unesco_url = site.get("unesco_url")

    fallback = {
        **site,
        "full_description": site.get("full_description") or site.get("short_description", ""),
        "source": site.get("source", "unesco_datahub"),
    }

    if not unesco_url:
        return fallback

    try:
        response = requests.get(
            unesco_url,
            timeout=10,
            headers=REQUEST_HEADERS
        )
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        title = soup.find("h1")
        title_text = title.get_text(" ", strip=True) if title else site.get("name", "")

        paragraphs = []
        for paragraph in soup.find_all("p"):
            text = paragraph.get_text(" ", strip=True)

            if len(text) > 80:
                paragraphs.append(text)

            if len(paragraphs) >= 12:
                break

        paragraphs = _filter_paragraphs_by_language(paragraphs, language)
        full_description = "\n\n".join(paragraphs).strip()

        if not full_description:
            full_description = site.get("full_description") or site.get("short_description", "")

        return {
            **site,
            "name": title_text or site.get("name", ""),
            "full_description": full_description,
            "source": "unesco_website_and_datahub",
        }

    except Exception:
        return fallback


def get_cached_or_fetch_site(site_id, language="en", refresh=False):
    language = (language or "en").lower()

    cached = None if refresh else _read_cache(site_id, language)

    if cached:
        return {
            "success": True,
            "site": cached,
            "from_cache": True
        }

    site = get_site_by_id(site_id)

    if not site:
        return {
            "success": False,
            "error": "Site not found"
        }

    english_cache = None if refresh else _read_cache(site_id, "en")

    if not english_cache:
        english_cache = fetch_unesco_page(site, language="en")
        english_cache["cache_language"] = "en"
        _write_cache(site_id, "en", english_cache)

    if language == "en":
        return {
            "success": True,
            "site": english_cache,
            "from_cache": False
        }

    translated_site = translate_payload(english_cache, language)
    translated_site["cache_language"] = language
    translated_site["translation_cache_version"] = TRANSLATION_CACHE_VERSION

    _write_cache(site_id, language, translated_site)

    return {
        "success": True,
        "site": translated_site,
        "from_cache": False
    }


def get_site_context_for_ai(site_id):
    result = get_cached_or_fetch_site(site_id, language="en", refresh=False)

    if not result["success"]:
        return None

    site = result["site"]

    return {
        "name": site.get("name", ""),
        "country": site.get("country", ""),
        "region": site.get("region", ""),
        "category": site.get("category", ""),
        "date_inscribed": site.get("date_inscribed", ""),
        "short_description": site.get("short_description", ""),
        "full_description": site.get("full_description", ""),
        "unesco_url": site.get("unesco_url", "")
    }
