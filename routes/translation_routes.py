from flask import Blueprint, jsonify, request

from services.translation_service import (
    get_supported_languages,
    translate_text,
    translate_payload,
)


translation_bp = Blueprint("translation", __name__)


@translation_bp.get("/languages")
def languages():
    return jsonify({
        "success": True,
        "languages": get_supported_languages()
    })


@translation_bp.post("/text")
def translate_single_text():
    data = request.get_json(silent=True) or {}

    text = data.get("text", "")
    target_language = data.get("target_language", "en")

    translated = translate_text(text, target_language)

    return jsonify({
        "success": True,
        "original": text,
        "translated": translated,
        "target_language": target_language
    })


@translation_bp.post("/payload")
def translate_any_payload():
    data = request.get_json(silent=True) or {}

    payload = data.get("payload")
    target_language = data.get("target_language", "en")

    translated = translate_payload(payload, target_language)

    return jsonify({
        "success": True,
        "translated": translated,
        "target_language": target_language
    })