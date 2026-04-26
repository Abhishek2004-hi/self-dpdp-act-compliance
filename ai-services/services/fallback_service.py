# =============================================================================
# services/fallback_service.py
# AI Developer 2 — Day 13 (Wed Apr 30) — WEEK 3
#
# TASK: AI fallback — on Groq timeout/error,
#       return pre-written template response with {is_fallback: true} in meta
#
# WHAT THIS FILE DOES:
#   Every AI endpoint calls get_fallback(endpoint_name) when Groq fails.
#   This keeps the API always returning a valid structured response.
#   Demo Day: AI service will NEVER return a 500 error.
# =============================================================================

import time

# ── Pre-written fallback templates for each endpoint ─────────────────────────
_FALLBACKS = {

    "categorise": {
        "category":   "Data Processing",
        "confidence": 0.0,
        "reasoning":  (
            "Automatic classification unavailable. "
            "This item has been placed in 'Data Processing' as a default. "
            "Please review and reclassify manually."
        )
    },

    "generate_report": {
        "title":             "DPDP Compliance Report — Service Unavailable",
        "executive_summary": (
            "The AI report generation service is temporarily unavailable. "
            "Your compliance items have been recorded and the report will be "
            "generated when the service is restored."
        ),
        "overview": (
            "This is a pre-written fallback report. The AI service encountered "
            "a temporary error while processing your compliance data. "
            "All submitted items are stored safely in the system."
        ),
        "top_items": [
            "AI service temporarily unavailable — manual review recommended",
            "Retry report generation once service is restored",
            "Contact your compliance officer for urgent assessments"
        ],
        "recommendations": [
            {
                "action":   "Retry report generation in 15 minutes",
                "priority": "High",
                "deadline": "Today"
            },
            {
                "action":   "Perform manual compliance review as interim measure",
                "priority": "Medium",
                "deadline": "This week"
            }
        ]
    },

    "query": {
        "answer": (
            "The AI query service is temporarily unavailable. "
            "For DPDP Act compliance questions, please refer to the official "
            "Digital Personal Data Protection Act 2023 documentation or "
            "consult your compliance officer."
        ),
        "sources": []
    },

    "health": {
        "status": "degraded",
        "model":  "llama-3.3-70b-versatile",
        "avg_response_ms": 0,
        "chroma_doc_count": 0,
        "uptime_seconds": 0,
        "cache": {"hits": 0, "misses": 0}
    }
}


def get_fallback(endpoint_name: str) -> dict:
    """
    Return the pre-written fallback response for the given endpoint.
    Always adds a meta object with is_fallback: true.

    Usage:
        result = groq.call_for_json(messages)
        if result is None:
            return jsonify(get_fallback("categorise")), 200
    """
    template = _FALLBACKS.get(endpoint_name, {
        "message":  "AI service temporarily unavailable. Please retry.",
        "is_error": True
    })

    # Deep copy so we don't mutate the template
    response = dict(template)

    response["meta"] = {
        "confidence":       0.0,
        "model_used":       "llama-3.3-70b-versatile",
        "tokens_used":      0,
        "response_time_ms": 0,
        "cached":           False,
        "is_fallback":      True,
        "fallback_reason":  "Groq API unavailable or timed out"
    }

    return response
