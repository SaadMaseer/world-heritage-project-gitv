from flask import Blueprint, jsonify, request, send_file

from services.ai_service import (
    ask_site_question,
    get_cached_answers_for_site,
    get_pdf_archive_path,
)


ai_bp = Blueprint("ai", __name__)


@ai_bp.post("/ask")
def ask():
    data = request.get_json(silent=True) or {}

    site_id = data.get("site_id", "").strip()
    question = data.get("question", "").strip()
    language = data.get("language", "en").strip()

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

    answers = get_cached_answers_for_site(site_id, language)

    return jsonify({
        "success": True,
        "count": len(answers),
        "answers": answers
    })


@ai_bp.get("/answers-pdf")
def answers_pdf():
    pdf_path = get_pdf_archive_path()

    return send_file(
        pdf_path,
        as_attachment=True,
        download_name="world_heritage_ai_answers_archive.pdf"
    )