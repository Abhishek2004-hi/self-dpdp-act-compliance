# =============================================================================
# routes/generate_report.py
# AI Developer 2 — Day 6 (Mon Apr 21) — WEEK 2
#
# TASK: Build POST /generate-report
#       Produce {title, executive_summary, overview,
#                top_items, recommendations} as JSON
#
# WHAT THIS FILE DOES:
#   Takes a list of compliance items and generates a full
#   structured compliance report using Groq.
# =============================================================================

import time
import json
from flask import Blueprint, request, jsonify
from services.groq_client import GroqClient

generate_report_bp = Blueprint("generate_report", __name__)
client = GroqClient()

FALLBACK_REPORT = {
    "title": "DPDP Compliance Report",
    "executive_summary": "Report generation temporarily unavailable. Please retry.",
    "overview": "AI service is currently unavailable.",
    "top_items": [],
    "recommendations": [],
    "meta": {
        "model_used":       "llama-3.3-70b-versatile",
        "tokens_used":      0,
        "response_time_ms": 0,
        "cached":           False,
        "is_fallback":      True
    }
}


@generate_report_bp.route("/generate-report", methods=["POST"])
def generate_report():
    """
    POST /generate-report
    Body: {
        "items": [
            {"title": "...", "category": "...", "status": "...", "score": 7}
        ],
        "organisation": "Acme Corp"   (optional)
    }
    Returns: { title, executive_summary, overview, top_items, recommendations, meta }
    """
    data = request.get_json()

    if not data or "items" not in data:
        return jsonify({"error": "Missing 'items' field"}), 400

    items = data["items"]
    if not isinstance(items, list) or len(items) == 0:
        return jsonify({"error": "'items' must be a non-empty list"}), 400
    if len(items) > 50:
        return jsonify({"error": "Max 50 items per report"}), 400

    organisation = data.get("organisation", "Organisation")

    # Format items for the prompt
    items_text = "\n".join([
        f"- {i+1}. {item.get('title','Untitled')} | "
        f"Category: {item.get('category','Unknown')} | "
        f"Status: {item.get('status','Unknown')} | "
        f"Score: {item.get('score','N/A')}/10"
        for i, item in enumerate(items)
    ])

    messages = [
        {
            "role": "system",
            "content": (
                "You are a DPDP Act compliance report generator. "
                "Respond ONLY in valid JSON. No markdown. No extra text."
            )
        },
        {
            "role": "user",
            "content": (
                f"Generate a professional DPDP compliance report for: {organisation}\n\n"
                f"Compliance Items:\n{items_text}\n\n"
                f"Return ONLY this JSON structure:\n"
                f'{{'
                f'"title": "DPDP Compliance Report — {organisation}", '
                f'"executive_summary": "2-3 sentence overall assessment", '
                f'"overview": "paragraph describing compliance posture", '
                f'"top_items": ["top concern 1", "top concern 2", "top concern 3"], '
                f'"recommendations": ['
                f'  {{"action": "specific action", "priority": "High/Medium/Low", "deadline": "30/60/90 days"}}'
                f']'
                f'}}'
            )
        }
    ]

    start = time.time()
    result = client.call_for_json(messages, temperature=0.4, max_tokens=1500)
    elapsed_ms = int((time.time() - start) * 1000)

    if result is None:
        return jsonify(FALLBACK_REPORT), 200

    result["meta"] = {
        "model_used":       "llama-3.3-70b-versatile",
        "tokens_used":      0,
        "response_time_ms": elapsed_ms,
        "cached":           False,
        "is_fallback":      False
    }

    return jsonify(result), 200
