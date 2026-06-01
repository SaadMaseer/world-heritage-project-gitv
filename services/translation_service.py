from deep_translator import GoogleTranslator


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

    try:
        return GoogleTranslator(source="auto", target=target_language).translate(text)
    except Exception:
        # this fallback keeps the app usable if the translation provider fails.
        return text


def translate_list(items, target_language="en"):
    translated_items = []

    for item in items:
        translated_items.append(translate_payload(item, target_language))

    return translated_items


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

    if isinstance(payload, dict):
        result = {}

        for key, value in payload.items():
            if key in protected_keys:
                result[key] = value
            else:
                result[key] = translate_payload(value, target_language)

        return result

    if isinstance(payload, list):
        return [translate_payload(item, target_language) for item in payload]

    if isinstance(payload, str):
        return translate_text(payload, target_language)

    return payload
