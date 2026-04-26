# =============================================================================
# routes/report_async.py
# AI Developer 2 — Day 11 (Mon Apr 28) — WEEK 3
#
# TASK: Async job processing for /generate-report
#       Return job_id immediately, background thread, webhook on complete
#
# WHAT THIS FILE DOES:
#   /generate-report-async returns a job_id instantly (no waiting).
#   A background thread processes the report.
#   When done, result is stored so /report-status/{job_id} can fetch it.
#   This prevents frontend timeouts on slow Groq responses.
# =============================================================================

import uuid
import time
import threading
import json
import logging
import requests as req
import os
from dotenv import load_dotenv
from flask import Blueprint, request, jsonify

load_dotenv()
logger = logging.getLogger(__name__)

report_async_bp = Blueprint("report_async", __name__)

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL        = "llama-3.3-70b-versatile"

# ── In-memory job store (dict: job_id → result) ───────────────────────────────
# In production this would be Redis, but in-memory works for demo
_jobs = {}   # { job_id: { "status": "pending/done/failed", "result": {...} } }


def _process_report_job(job_id: str, items: list, organisation: str, webhook_url: str = None):
    """
    Runs in a background thread.
    Calls Groq, stores result in _jobs, optionally calls webhook.
    """
    try:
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
                "content": "You are a DPDP compliance report generator. Respond ONLY in valid JSON."
            },
            {
                "role": "user",
                "content": (
                    f"Generate a compliance report for: {organisation}\n\n"
                    f"Items:\n{items_text}\n\n"
                    f"Return ONLY:\n"
                    f'{{"title":"...","executive_summary":"...","overview":"...",'
                    f'"top_items":["..."],"recommendations":[{{"action":"...","priority":"High/Medium/Low","deadline":"30/60/90 days"}}]}}'
                )
            }
        ]

        api_key = os.getenv("GROQ_API_KEY")
        start   = time.time()

        response = req.post(
            GROQ_API_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type":  "application/json"
            },
            json={
                "model":       MODEL,
                "messages":    messages,
                "temperature": 0.4,
                "max_tokens":  1500
            },
            timeout=60
        )
        response.raise_for_status()

        data       = response.json()
        raw_text   = data["choices"][0]["message"]["content"]
        tokens     = data.get("usage", {}).get("total_tokens", 0)
        elapsed_ms = int((time.time() - start) * 1000)

        # Strip markdown fences
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0].strip()

        result = json.loads(cleaned)
        result["meta"] = {
            "model_used":       MODEL,
            "tokens_used":      tokens,
            "response_time_ms": elapsed_ms,
            "cached":           False,
            "is_fallback":      False
        }

        _jobs[job_id] = {"status": "done", "result": result}
        logger.info(f"Job {job_id} completed in {elapsed_ms}ms")

        # ── Fire webhook if provided ──────────────────────────────────────────
        if webhook_url:
            try:
                req.post(webhook_url, json={"job_id": job_id, "status": "done"}, timeout=10)
                logger.info(f"Webhook fired for job {job_id}")
            except Exception as e:
                logger.warning(f"Webhook failed for job {job_id}: {e}")

    except Exception as e:
        logger.error(f"Job {job_id} failed: {e}")
        _jobs[job_id] = {
            "status": "failed",
            "result": {
                "title":             "Report Failed",
                "executive_summary": "Report generation failed. Please retry.",
                "overview":          str(e),
                "top_items":         [],
                "recommendations":   [],
                "meta": {"is_fallback": True}
            }
        }


@report_async_bp.route("/generate-report-async", methods=["POST"])
def generate_report_async():
    """
    POST /generate-report-async
    Body: { "items": [...], "organisation": "...", "webhook_url": "..." }
    Returns immediately: { "job_id": "uuid", "status": "pending" }
    """
    data = request.get_json()

    if not data or "items" not in data:
        return jsonify({"error": "Missing 'items' field"}), 400

    items        = data["items"]
    organisation = data.get("organisation", "Organisation")
    webhook_url  = data.get("webhook_url")

    if not isinstance(items, list) or len(items) == 0:
        return jsonify({"error": "'items' must be a non-empty list"}), 400
    if len(items) > 50:
        return jsonify({"error": "Max 50 items per report"}), 400

    job_id = str(uuid.uuid4())
    _jobs[job_id] = {"status": "pending", "result": None}

    # Start background thread — returns to caller immediately
    thread = threading.Thread(
        target=_process_report_job,
        args=(job_id, items, organisation, webhook_url),
        daemon=True
    )
    thread.start()

    return jsonify({"job_id": job_id, "status": "pending"}), 202


@report_async_bp.route("/report-status/<job_id>", methods=["GET"])
def report_status(job_id: str):
    """
    GET /report-status/<job_id>
    Poll this after /generate-report-async.
    Returns status: pending | done | failed
    """
    job = _jobs.get(job_id)
    if not job:
        return jsonify({"error": f"Job '{job_id}' not found"}), 404

    if job["status"] == "pending":
        return jsonify({"job_id": job_id, "status": "pending"}), 202

    return jsonify({"job_id": job_id, "status": job["status"], **job["result"]}), 200
