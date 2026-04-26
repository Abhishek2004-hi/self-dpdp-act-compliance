# =============================================================================
# routes/health.py
# AI Developer 2 — Day 7 (Tue Apr 22) — WEEK 2
#
# TASK: Build GET /health
#       Return model name, avg response time (last 10),
#       ChromaDB doc count, uptime, cache stats
#
# WHAT THIS FILE DOES:
#   A status dashboard for the AI service.
#   The Java backend and Demo Day both call this to verify AI is alive.
# =============================================================================

import time
from flask import Blueprint, jsonify

health_bp = Blueprint("health", __name__)

# ── Shared state (imported and updated by other routes) ───────────────────────
# app.py sets these on startup
_start_time      = time.time()
_response_times  = []   # rolling list of last 10 response times in ms
_cache_hits      = 0
_cache_misses    = 0


def record_response_time(ms: int):
    """Call this from any route after a Groq call to track timing."""
    _response_times.append(ms)
    if len(_response_times) > 10:
        _response_times.pop(0)


def increment_cache_hit():
    global _cache_hits
    _cache_hits += 1


def increment_cache_miss():
    global _cache_misses
    _cache_misses += 1


@health_bp.route("/health", methods=["GET"])
def health():
    """
    GET /health
    Returns service status, model info, performance stats, cache stats.
    """
    # Average response time of last 10 calls
    avg_ms = (
        int(sum(_response_times) / len(_response_times))
        if _response_times else 0
    )

    # ChromaDB document count (safe — returns 0 if ChromaDB unavailable)
    chroma_count = 0
    try:
        from services.chroma_client import ChromaClient
        chroma_count = ChromaClient().collection.count()
    except Exception:
        chroma_count = 0

    uptime_seconds = int(time.time() - _start_time)

    return jsonify({
        "status":            "ok",
        "model":             "llama-3.3-70b-versatile",
        "avg_response_ms":   avg_ms,
        "chroma_doc_count":  chroma_count,
        "uptime_seconds":    uptime_seconds,
        "cache": {
            "hits":   _cache_hits,
            "misses": _cache_misses
        }
    }), 200
