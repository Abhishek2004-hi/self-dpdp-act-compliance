# =============================================================================
# routes/categorise_v2.py  (replaces categorise.py from Day 3)
# AI Developer 2 — Day 9 (Thu Apr 24) — WEEK 2
#
# TASK: Add meta object to ALL responses
#       {confidence, model_used, tokens_used, response_time_ms, cached: bool}
#
# WHAT THIS FILE DOES:
#   Upgraded /categorise that:
#   1. Extracts token count from the Groq API response
#   2. Tracks response time precisely
#   3. Adds full meta object to every response
#   4. Uses the Redis cache via cache_service
# =============================================================================

import time
import json
import logging
import requests as req
import os
from dotenv import load_dotenv
from flask import Blueprint, request, jsonify
from services.cache_service import cached_call, make_cache_key

load_dotenv()
logger = logging.getLogger(__name__)

categorise_v2_bp = Blueprint("categorise_v2", __name__)

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL        = "llama-3.3-70b-versatile"

DPDP_CATEGORIES = [
    "Data Collection", "Data Storage", "Data Processing",
    "Consent Management", "Data Breach", "Third-Party Sharing",
    "Data Retention", "User Rights"
]


def _call_groq_with_meta(messages: list, temperature: float = 0.1):
    """
    Direct Groq call that also captures token count.
    Returns (parsed_json, tokens_used) or (None, 0) on failure.
    """
    api_key = os.getenv("GROQ_API_KEY")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type":  "application/json"
    }
    payload = {
        "model":       MODEL,
        "messages":    messages,
        "temperature": temperature,
        "max_tokens":  500
    }

    for attempt in range(3):
        try:
            response = req.post(GROQ_API_URL, headers=headers, json=payload, timeout=30)
            response.raise_for_status()
            data        = response.json()
            raw_text    = data["choices"][0]["message"]["content"]
            tokens_used = data.get("usage", {}).get("total_tokens", 0)

            # Strip markdown fences
            cleaned = raw_text.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0].strip()

            parsed = json.loads(cleaned)
            return parsed, tokens_used

        except Exception as e:
            logger.warning(f"Attempt {attempt+1} failed: {e}")
            if attempt < 2:
                time.sleep(2 ** attempt)

    return None, 0


@categorise_v2_bp.route("/categorise", methods=["POST"])
def categorise():
    data = request.get_json()

    if not data or "text" not in data:
        return jsonify({"error": "Missing 'text' field"}), 400

    text = data["text"].strip()
    if not text:
        return jsonify({"error": "'text' cannot be empty"}), 400
    if len(text) > 5000:
        return jsonify({"error": "Max 5000 characters"}), 400

    fresh = data.get("fresh", False)   # skip cache if fresh=true
    categories_str = " | ".join(DPDP_CATEGORIES)

    messages = [
        {
            "role": "system",
            "content": "You are a DPDP Act compliance expert. Respond ONLY in valid JSON."
        },
        {
            "role": "user",
            "content": (
                f"Classify into ONE category: {categories_str}\n\n"
                f"Item: {text}\n\n"
                f'Reply with ONLY: {{"category": "...", "confidence": 0.95, "reasoning": "..."}}'
            )
        }
    ]

    prompt_key = f"categorise:{text}"
    start = time.time()

    # Check cache first (unless fresh=True)
    if not fresh:
        from services.cache_service import get_from_cache
        cached = get_from_cache(prompt_key)
        if cached:
            return jsonify(cached), 200

    # Call Groq with token tracking
    result, tokens = _call_groq_with_meta(messages)
    elapsed_ms = int((time.time() - start) * 1000)

    if result is None:
        return jsonify({
            "category":   "Data Processing",
            "confidence": 0.0,
            "reasoning":  "AI temporarily unavailable.",
            "meta": {
                "confidence":       0.0,
                "model_used":       MODEL,
                "tokens_used":      0,
                "response_time_ms": elapsed_ms,
                "cached":           False,
                "is_fallback":      True
            }
        }), 200

    confidence = max(0.0, min(1.0, float(result.get("confidence", 0.5))))
    if result.get("category") not in DPDP_CATEGORIES:
        result["category"] = "Data Processing"

    final = {
        "category":   result.get("category"),
        "confidence": confidence,
        "reasoning":  result.get("reasoning", ""),
        "meta": {
            "confidence":       confidence,
            "model_used":       MODEL,
            "tokens_used":      tokens,
            "response_time_ms": elapsed_ms,
            "cached":           False,
            "is_fallback":      False
        }
    }

    # Save to cache
    from services.cache_service import save_to_cache
    save_to_cache(prompt_key, final)

    return jsonify(final), 200
