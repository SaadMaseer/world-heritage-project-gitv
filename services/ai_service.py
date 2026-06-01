import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from difflib import SequenceMatcher

import google.generativeai as genai
from flask import current_app
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

from services.translation_service import translate_text
from services.unesco_cache_service import get_site_context_for_ai


CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "cache" / "ai_answers"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

INDEX_FILE = CACHE_DIR / "answers_index.json"
PDF_FILE = CACHE_DIR / "ai_answers_archive.pdf"


def _load_index():
    if not INDEX_FILE.exists():
        return []

    with open(INDEX_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def _save_index(items):
    with open(INDEX_FILE, "w", encoding="utf-8") as file:
        json.dump(items, file, ensure_ascii=False, indent=2)


def _normalize_question(question):
    question = (question or "").lower().strip()
    question = re.sub(r"\s+", " ", question)
    question = re.sub(r"[^\w\såäöÅÄÖ]", "", question)
    return question


def _make_cache_key(site_id, question, language):
    normalized = f"{site_id}|{language}|{_normalize_question(question)}"
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _find_exact_cached_answer(site_id, question, language):
    cache_key = _make_cache_key(site_id, question, language)

    for item in _load_index():
        if item.get("cache_key") == cache_key:
            return item

    return None


def _find_similar_cached_answer(site_id, question, language):
    normalized_question = _normalize_question(question)
    best_match = None
    best_score = 0

    for item in _load_index():
        if item.get("site_id") != site_id:
            continue

        if item.get("language") != language:
            continue

        score = SequenceMatcher(
            None,
            normalized_question,
            item.get("normalized_question", "")
        ).ratio()

        if score > best_score:
            best_score = score
            best_match = item

    if best_score >= 0.86:
        return best_match

    return None


def _rebuild_pdf_archive():
    items = _load_index()

    document = SimpleDocTemplate(
        str(PDF_FILE),
        pagesize=A4,
        title="World Heritage AI Answer Archive"
    )

    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph("World Heritage AI Answer Archive", styles["Title"]))
    story.append(Spacer(1, 16))

    if not items:
        story.append(Paragraph("No AI answers have been saved yet.", styles["Normal"]))
    else:
        for item in items:
            title = f"{item.get('site_name', item.get('site_id'))} - {item.get('language', 'en')}"
            story.append(Paragraph(title, styles["Heading2"]))

            created_at = item.get("created_at", "")
            story.append(Paragraph(f"<b>Saved:</b> {created_at}", styles["Normal"]))

            question = item.get("question", "")
            answer = item.get("answer", "")

            story.append(Paragraph(f"<b>Question:</b> {question}", styles["Normal"]))
            story.append(Spacer(1, 6))
            story.append(Paragraph(f"<b>Answer:</b> {answer}", styles["Normal"]))
            story.append(Spacer(1, 18))

    document.build(story)


def _save_answer(site_id, site_name, question, answer, language, source):
    items = _load_index()

    cache_key = _make_cache_key(site_id, question, language)

    item = {
        "cache_key": cache_key,
        "site_id": site_id,
        "site_name": site_name,
        "question": question,
        "normalized_question": _normalize_question(question),
        "answer": answer,
        "language": language,
        "source": source,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    items = [existing for existing in items if existing.get("cache_key") != cache_key]
    items.append(item)

    _save_index(items)
    _rebuild_pdf_archive()

    return item


def _fallback_answer(site_context, question):
    name = site_context.get("name", "this World Heritage site")
    description = site_context.get("full_description") or site_context.get("short_description")

    if not description:
        description = "No detailed UNESCO text is available locally yet."

    return (
        f"{name} is a UNESCO World Heritage site. "
        f"Based on the locally saved site information: {description[:900]}"
    )


def _ask_gemini(site_context, question):
    api_key = current_app.config.get("GOOGLE_API_KEY")
    model_name = current_app.config.get("GEMINI_MODEL", "gemini-2.5-flash")

    if not api_key:
        return _fallback_answer(site_context, question)

    genai.configure(api_key=api_key)

    model = genai.GenerativeModel(model_name)

    prompt = f"""
You are a restricted UNESCO World Heritage assistant.

Rules:
1. Answer only about this specific World Heritage site.
2. Use only the official/local saved UNESCO context below.
3. If the question is unrelated to this site, say that you can only answer questions about this site.
4. Maximum 300 words.
5. Use clear paragraphs. No wall of text.

Site context:
Name: {site_context.get("name")}
Country: {site_context.get("country")}
Region: {site_context.get("region")}
UNESCO URL: {site_context.get("unesco_url")}

Official/local saved text:
{site_context.get("full_description")}

User question:
{question}
"""

    try:
        response = model.generate_content(prompt)
        answer = (response.text or "").strip()

        words = answer.split()

        if len(words) > 300:
            answer = " ".join(words[:300])

        return answer

    except Exception:
        return _fallback_answer(site_context, question)


def ask_site_question(site_id, question, language="en"):
    language = (language or "en").lower()
    question = (question or "").strip()

    if not site_id:
        return {
            "success": False,
            "error": "site_id is required"
        }

    if not question:
        return {
            "success": False,
            "error": "question is required"
        }

    exact_cached = _find_exact_cached_answer(site_id, question, language)

    if exact_cached:
        return {
            "success": True,
            "answer": exact_cached["answer"],
            "source": "local_pdf_json_cache_exact",
            "pdf_archive": str(PDF_FILE)
        }

    similar_cached = _find_similar_cached_answer(site_id, question, language)

    if similar_cached:
        return {
            "success": True,
            "answer": similar_cached["answer"],
            "source": "local_pdf_json_cache_similar",
            "pdf_archive": str(PDF_FILE)
        }

    site_context = get_site_context_for_ai(site_id)

    if not site_context:
        return {
            "success": False,
            "error": "Site context not found"
        }

    english_answer = _ask_gemini(site_context, question)

    if language != "en":
        final_answer = translate_text(english_answer, language)
    else:
        final_answer = english_answer

    saved = _save_answer(
        site_id=site_id,
        site_name=site_context.get("name", site_id),
        question=question,
        answer=final_answer,
        language=language,
        source="gemini_new_answer"
    )

    return {
        "success": True,
        "answer": saved["answer"],
        "source": "gemini_new_answer_saved_to_pdf",
        "pdf_archive": str(PDF_FILE)
    }


def get_cached_answers_for_site(site_id, language=None):
    answers = []

    for item in _load_index():
        if item.get("site_id") != site_id:
            continue

        if language and item.get("language") != language:
            continue

        answers.append(item)

    return answers


def get_pdf_archive_path():
    if not PDF_FILE.exists():
        _rebuild_pdf_archive()

    return PDF_FILE