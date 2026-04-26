# =============================================================================
# routes/query.py
# AI Developer 2 — Day 5 (Fri Apr 18) — WEEK 1
#
# TASK: Build POST /query
#       Embed question → retrieve top-3 ChromaDB chunks →
#       inject as context → call Groq → return answer + sources
#
# WHAT THIS FILE DOES:
#   This is the RAG (Retrieval Augmented Generation) query endpoint.
#   Instead of asking the AI from memory, you first search your
#   ChromaDB knowledge base, then give those results to Groq as context.
# =============================================================================

import time
from flask import Blueprint, request, jsonify
from services.groq_client import GroqClient
from services.chroma_client import ChromaClient

query_bp = Blueprint("query", __name__)
groq   = GroqClient()
chroma = ChromaClient()

FALLBACK_RESPONSE = {
    "answer":  "AI service temporarily unavailable. Please retry in a moment.",
    "sources": [],
    "meta": {
        "model_used":       "llama-3.3-70b-versatile",
        "tokens_used":      0,
        "response_time_ms": 0,
        "cached":           False,
        "is_fallback":      True
    }
}


@query_bp.route("/query", methods=["POST"])
def query():
    """
    POST /query
    Body: { "question": "What are consent requirements under DPDP Act?" }
    Returns: { answer, sources: [...], meta }
    """
    data = request.get_json()

    if not data or "question" not in data:
        return jsonify({"error": "Missing 'question' field"}), 400

    question = data["question"].strip()
    if not question:
        return jsonify({"error": "'question' cannot be empty"}), 400
    if len(question) > 2000:
        return jsonify({"error": "Question too long. Max 2000 characters."}), 400

    start = time.time()

    # ── Step 1: Retrieve top-3 relevant chunks from ChromaDB ─────────────────
    try:
        chunks = chroma.query(question, top_k=3)
    except Exception as e:
        chunks = []

    # ── Step 2: Build context string from retrieved chunks ───────────────────
    if chunks:
        context = "\n\n".join([f"[Source {i+1}]: {c}" for i, c in enumerate(chunks)])
    else:
        context = "No specific knowledge base documents found for this query."

    # ── Step 3: Call Groq with context injected ───────────────────────────────
    messages = [
        {
            "role": "system",
            "content": (
                "You are a DPDP Act compliance expert assistant. "
                "Answer questions using ONLY the provided context. "
                "If the context does not contain the answer, say so clearly. "
                "Be concise and professional."
            )
        },
        {
            "role": "user",
            "content": (
                f"Context from knowledge base:\n{context}\n\n"
                f"Question: {question}\n\n"
                f"Provide a clear, professional answer based on the context above."
            )
        }
    ]

    answer = groq.call(messages, temperature=0.3)
    elapsed_ms = int((time.time() - start) * 1000)

    if answer is None:
        return jsonify(FALLBACK_RESPONSE), 200

    return jsonify({
        "answer":  answer,
        "sources": chunks,
        "meta": {
            "model_used":       "llama-3.3-70b-versatile",
            "tokens_used":      0,
            "response_time_ms": elapsed_ms,
            "cached":           False,
            "is_fallback":      False
        }
    }), 200
