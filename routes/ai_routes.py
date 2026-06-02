from flask import Blueprint, jsonify, request, send_file

from services.ai_service import (
    ask_site_question,
    get_cached_answers_for_site,
    get_pdf_archive_path,
)
from services.subscription_service import get_subscription


ai_bp = Blueprint("ai", __name__)


def require_active_subscription(subscription_id):
    try:
        subscription_id = int(subscription_id)
    except (TypeError, ValueError):
        return None, (
            jsonify({
                "success": False,
                "requires_subscription": True,
                "error": "An active premium subscription is required to use the AI assistant.",
            }),
            403,
        )

    result = get_subscription(subscription_id)

    if not result["success"] or not result["subscription"].active:
        return None, (
            jsonify({
                "success": False,
                "requires_subscription": True,
                "error": "An active premium subscription is required to use the AI assistant.",
            }),
            403,
        )

    return result["subscription"], None


@ai_bp.post("/ask")
def ask():
    data = request.get_json(silent=True) or {}

    site_id = data.get("site_id", "").strip()
    question = data.get("question", "").strip()
    language = data.get("language", "en").strip()

    if not site_id or not question:
        result = ask_site_question(
            site_id=site_id,
            question=question,
            language=language
        )
        return jsonify(result), 400

    _, error_response = require_active_subscription(data.get("subscription_id"))

    if error_response:
        return error_response

    result = ask_site_question(
        site_id=site_id,
        question=question,
        language=language
    )

    status_code = 200 if result.get("success") else 400
    return jsonify(result), status_code


@ai_bp.get("/site-cache/<site_id>")
def site_cache(site_id):
    language = request.args.get("language")
    _, error_response = require_active_subscription(
        request.args.get("subscription_id")
    )

    if error_response:
        return error_response

    answers = get_cached_answers_for_site(site_id, language)

    return jsonify({
        "success": True,
        "count": len(answers),
        "answers": answers
    })


@ai_bp.get("/answers-pdf")
def answers_pdf():
    _, error_response = require_active_subscription(
        request.args.get("subscription_id")
    )

    if error_response:
        return error_response

    pdf_path = get_pdf_archive_path()

    return send_file(
        pdf_path,
        as_attachment=True,
        download_name="world_heritage_ai_answers_archive.pdf"
    )
