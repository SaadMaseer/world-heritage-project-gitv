from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

import requests
from bs4 import BeautifulSoup
from deep_translator import GoogleTranslator
from services.windows_tls_service import (
    WindowsTrustTlsAdapter,
    build_windows_ca_bundle,
)


MAX_TRANSLATION_WORKERS = 6
TRANSLATION_WINDOWS_CA_BUNDLE = "translation-windows-ca-bundle.pem"

SUPPORTED_LANGUAGES = {
    "en": "English",
    "sv": "Swedish",
    "de": "German",
    "fr": "French",
    "es": "Spanish",
    "it": "Italian",
    "ar": "Arabic",
    "uk": "Ukrainian",
    "pl": "Polish"
}


def get_supported_languages():
    return SUPPORTED_LANGUAGES


@lru_cache(maxsize=1)
def _build_windows_ca_bundle():
    return build_windows_ca_bundle(TRANSLATION_WINDOWS_CA_BUNDLE)


def _translate_with_windows_trust(text, target_language):
    ca_bundle = _build_windows_ca_bundle()

    if not ca_bundle:
        return text

    session = requests.Session()
    session.mount(
        "https://translate.google.com/",
        WindowsTrustTlsAdapter(ca_bundle),
    )
    response = session.get(
        "https://translate.google.com/m",
        params={
            "sl": "auto",
            "tl": target_language,
            "q": text,
        },
        timeout=8,
        verify=ca_bundle,
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    element = soup.find("div", {"class": "t0"})

    if not element:
        element = soup.find("div", {"class": "result-container"})

    return element.get_text(strip=True) if element else text


@lru_cache(maxsize=4096)
def _translate_text_cached(text, target_language):
    try:
        translated = GoogleTranslator(
            source="auto",
            target=target_language,
        ).translate(text)
        return translated or text
    except requests.exceptions.SSLError:
        try:
            return _translate_with_windows_trust(text, target_language)
        except Exception:
            return text
    except Exception:
        # this fallback keeps the app usable if the translation provider fails.
        return text


def translate_text(text, target_language="en"):
    # this uses deep-translator for automatic translation.
    # it keeps English text unchanged to avoid unnecessary API calls.
    if text is None:
        return ""

    text = str(text).strip()

    if not text:
        return ""

    target_language = (target_language or "en").lower()

    if target_language == "en":
        return text

    if target_language not in SUPPORTED_LANGUAGES:
        return text

    return _translate_text_cached(text, target_language)


def translate_texts(texts, target_language="en"):
    unique_texts = list(dict.fromkeys(texts))

    if len(unique_texts) <= 1:
        return [translate_text(text, target_language) for text in unique_texts]

    worker_count = min(MAX_TRANSLATION_WORKERS, len(unique_texts))

    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        return list(executor.map(
            lambda text: translate_text(text, target_language),
            unique_texts,
        ))


def translate_list(items, target_language="en"):
    return translate_payload(items, target_language)


def _collect_payload_texts(payload, protected_keys, texts):
    if isinstance(payload, dict):
        for key, value in payload.items():
            if key not in protected_keys:
                _collect_payload_texts(value, protected_keys, texts)
        return

    if isinstance(payload, list):
        for item in payload:
            _collect_payload_texts(item, protected_keys, texts)
        return

    if isinstance(payload, str) and payload.strip():
        texts.append(payload)


def _apply_payload_translations(payload, protected_keys, translations):
    if isinstance(payload, dict):
        return {
            key: (
                value
                if key in protected_keys
                else _apply_payload_translations(value, protected_keys, translations)
            )
            for key, value in payload.items()
        }

    if isinstance(payload, list):
        return [
            _apply_payload_translations(item, protected_keys, translations)
            for item in payload
        ]

    if isinstance(payload, str):
        return translations.get(payload, payload)

    return payload


def translate_payload(payload, target_language="en"):
    # this translates nested dictionaries/lists while keeping technical fields unchanged.
    if target_language == "en":
        return payload

    protected_keys = {
        "id",
        "latitude",
        "longitude",
        "distance_km",
        "image_url",
        "unesco_url",
        "url",
        "country_code",
        "source_url",
        "cache_language",
        "criteria"
    }

    texts = []
    _collect_payload_texts(payload, protected_keys, texts)
    unique_texts = list(dict.fromkeys(texts))
    translated_texts = translate_texts(unique_texts, target_language)
    translations = dict(zip(unique_texts, translated_texts))

    return _apply_payload_translations(payload, protected_keys, translations)
