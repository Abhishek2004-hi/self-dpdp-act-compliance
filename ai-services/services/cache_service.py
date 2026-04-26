# =============================================================================
# services/cache_service.py
# AI Developer 2 — Day 8 (Wed Apr 23) — WEEK 2
#
# TASK: Redis AI cache — SHA256 cache key, 15 min TTL,
#       increment hit/miss counters, skip cache for fresh requests
#
# WHAT THIS FILE DOES:
#   Wraps every AI call with a Redis cache.
#   Same input → same cache key → return stored result instantly.
#   Saves Groq API calls and makes the demo faster.
# =============================================================================

import os
import json
import hashlib
import logging
import redis
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

CACHE_TTL_SECONDS = 900   # 15 minutes

# ── Stats counters (in-memory, also visible on /health) ──────────────────────
_hits   = 0
_misses = 0


def _get_redis():
    """Return a Redis connection. Returns None if Redis is unavailable."""
    try:
        r = redis.Redis(
            host=os.getenv("REDIS_HOST", "localhost"),
            port=int(os.getenv("REDIS_PORT", 6379)),
            decode_responses=True,
            socket_connect_timeout=2
        )
        r.ping()
        return r
    except Exception as e:
        logger.warning(f"Redis unavailable: {e}. Cache disabled for this request.")
        return None


def make_cache_key(prompt_text: str) -> str:
    """
    SHA256 hash of the full prompt → unique cache key.
    Same input always produces the same key.
    """
    hash_val = hashlib.sha256(prompt_text.encode("utf-8")).hexdigest()
    return f"ai_cache:{hash_val}"


def get_from_cache(prompt_text: str):
    """
    Check Redis for a cached result.
    Returns parsed dict if found, None if miss or Redis down.
    """
    global _misses, _hits

    r = _get_redis()
    if r is None:
        _misses += 1
        return None

    key = make_cache_key(prompt_text)
    try:
        cached = r.get(key)
        if cached:
            _hits += 1
            logger.info(f"Cache HIT — key: {key[:20]}...")
            result = json.loads(cached)
            # Mark as cached in the meta field
            if "meta" in result:
                result["meta"]["cached"] = True
            return result
        else:
            _misses += 1
            logger.info(f"Cache MISS — key: {key[:20]}...")
            return None
    except Exception as e:
        logger.error(f"Redis GET error: {e}")
        _misses += 1
        return None


def save_to_cache(prompt_text: str, result: dict):
    """
    Save AI result to Redis with 15-minute TTL.
    Skips silently if Redis is unavailable.
    """
    r = _get_redis()
    if r is None:
        return

    key = make_cache_key(prompt_text)
    try:
        r.setex(key, CACHE_TTL_SECONDS, json.dumps(result))
        logger.info(f"Cache SAVED — key: {key[:20]}... TTL: {CACHE_TTL_SECONDS}s")
    except Exception as e:
        logger.error(f"Redis SET error: {e}")


def get_cache_stats() -> dict:
    """Return hit/miss stats — used by /health endpoint."""
    return {"hits": _hits, "misses": _misses}


# =============================================================================
# cached_call() — THE MAIN FUNCTION your routes will use
#
# Usage:
#   result = cached_call(prompt_key, lambda: client.call_for_json(messages))
#
# Parameters:
#   prompt_text : the full prompt string (used to build the cache key)
#   call_fn     : a lambda that makes the actual Groq call
#   fresh       : if True, skip cache and always call Groq (for fresh reports)
# =============================================================================
def cached_call(prompt_text: str, call_fn, fresh: bool = False):
    """
    Check cache → if hit return cached result.
    If miss (or fresh=True) → call Groq → save result → return it.
    """
    if not fresh:
        cached = get_from_cache(prompt_text)
        if cached is not None:
            return cached

    # Cache miss or fresh=True — call the AI
    result = call_fn()

    if result is not None:
        save_to_cache(prompt_text, result)

    return result
