# =============================================================================
# tests/test_ai_dev2.py
# AI Developer 2 — Week 2 Day 10 + Week 3
#
# TASK: Week 2 AI quality review + pytest tests
#       Groq API is MOCKED — tests run without live network access
#
# HOW TO RUN:
#   pip install pytest
#   cd ai-service
#   pytest tests/test_ai_dev2.py -v
# =============================================================================

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import json
import pytest
from unittest.mock import patch, MagicMock


# =============================================================================
# ── UNIT TESTS: GroqClient ────────────────────────────────────────────────────
# =============================================================================

class TestGroqClient:

    def test_init_raises_if_no_api_key(self):
        """GroqClient must raise ValueError when GROQ_API_KEY is missing."""
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("GROQ_API_KEY", None)
            from services.groq_client import GroqClient
            with pytest.raises(ValueError, match="GROQ_API_KEY"):
                GroqClient()

    def test_call_returns_text_on_success(self):
        """call() returns the AI reply text on a successful API response."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "Groq is working"}}],
            "usage":   {"total_tokens": 50}
        }
        mock_response.raise_for_status = MagicMock()

        with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_test"}):
            with patch("services.groq_client.requests.post", return_value=mock_response):
                from services.groq_client import GroqClient
                client = GroqClient()
                result = client.call([{"role": "user", "content": "hello"}])
                assert result == "Groq is working"

    def test_call_returns_none_after_all_retries_fail(self):
        """call() returns None when all 3 retry attempts fail."""
        with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_test"}):
            with patch("services.groq_client.requests.post", side_effect=Exception("network error")):
                with patch("services.groq_client.time.sleep"):  # skip actual waiting
                    from services.groq_client import GroqClient
                    client = GroqClient()
                    result = client.call([{"role": "user", "content": "hello"}])
                    assert result is None

    def test_call_for_json_parses_valid_json(self):
        """call_for_json() returns a dict when AI returns valid JSON."""
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "choices": [{"message": {"content": '{"category": "Data Storage", "confidence": 0.9, "reasoning": "test"}'}}],
            "usage":   {"total_tokens": 80}
        }
        mock_response.raise_for_status = MagicMock()

        with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_test"}):
            with patch("services.groq_client.requests.post", return_value=mock_response):
                from services.groq_client import GroqClient
                client = GroqClient()
                result = client.call_for_json([{"role": "user", "content": "classify"}])
                assert isinstance(result, dict)
                assert result["category"] == "Data Storage"
                assert result["confidence"] == 0.9

    def test_call_for_json_strips_markdown_fences(self):
        """call_for_json() handles ```json ... ``` fences from the model."""
        raw = '```json\n{"category": "Consent Management", "confidence": 0.8, "reasoning": "test"}\n```'
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "choices": [{"message": {"content": raw}}],
            "usage":   {"total_tokens": 60}
        }
        mock_response.raise_for_status = MagicMock()

        with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_test"}):
            with patch("services.groq_client.requests.post", return_value=mock_response):
                from services.groq_client import GroqClient
                client = GroqClient()
                result = client.call_for_json([{"role": "user", "content": "classify"}])
                assert result is not None
                assert result["category"] == "Consent Management"

    def test_call_for_json_returns_none_on_invalid_json(self):
        """call_for_json() returns None when AI returns non-JSON text."""
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "This is not JSON at all"}}],
            "usage":   {"total_tokens": 20}
        }
        mock_response.raise_for_status = MagicMock()

        with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_test"}):
            with patch("services.groq_client.requests.post", return_value=mock_response):
                from services.groq_client import GroqClient
                client = GroqClient()
                result = client.call_for_json([{"role": "user", "content": "classify"}])
                assert result is None


# =============================================================================
# ── UNIT TESTS: cache_service ─────────────────────────────────────────────────
# =============================================================================

class TestCacheService:

    def test_make_cache_key_is_deterministic(self):
        """Same input always produces the same cache key."""
        from services.cache_service import make_cache_key
        key1 = make_cache_key("test prompt")
        key2 = make_cache_key("test prompt")
        assert key1 == key2

    def test_make_cache_key_differs_for_different_inputs(self):
        """Different inputs produce different cache keys."""
        from services.cache_service import make_cache_key
        key1 = make_cache_key("prompt A")
        key2 = make_cache_key("prompt B")
        assert key1 != key2

    def test_cache_returns_none_when_redis_unavailable(self):
        """get_from_cache() returns None gracefully when Redis is down."""
        with patch("services.cache_service._get_redis", return_value=None):
            from services.cache_service import get_from_cache
            result = get_from_cache("any prompt")
            assert result is None

    def test_cached_call_skips_cache_when_fresh_true(self):
        """cached_call() calls the function directly when fresh=True."""
        expected = {"category": "Data Breach", "confidence": 0.9}
        call_fn  = MagicMock(return_value=expected)

        with patch("services.cache_service._get_redis", return_value=None):
            from services.cache_service import cached_call
            result = cached_call("test prompt", call_fn, fresh=True)
            call_fn.assert_called_once()
            assert result == expected


# =============================================================================
# ── UNIT TESTS: fallback_service ─────────────────────────────────────────────
# =============================================================================

class TestFallbackService:

    def test_get_fallback_categorise_has_required_fields(self):
        """Categorise fallback must have category, confidence, reasoning, meta."""
        from services.fallback_service import get_fallback
        result = get_fallback("categorise")
        assert "category"   in result
        assert "confidence" in result
        assert "reasoning"  in result
        assert "meta"       in result
        assert result["meta"]["is_fallback"] is True

    def test_get_fallback_report_has_required_fields(self):
        """Report fallback must have all 5 report fields plus meta."""
        from services.fallback_service import get_fallback
        result = get_fallback("generate_report")
        assert "title"             in result
        assert "executive_summary" in result
        assert "overview"          in result
        assert "top_items"         in result
        assert "recommendations"   in result
        assert result["meta"]["is_fallback"] is True

    def test_get_fallback_unknown_endpoint_returns_safe_default(self):
        """get_fallback() with unknown name returns a safe dict with meta."""
        from services.fallback_service import get_fallback
        result = get_fallback("nonexistent_endpoint")
        assert "meta" in result
        assert result["meta"]["is_fallback"] is True


# =============================================================================
# ── UNIT TESTS: Flask routes (using Flask test client) ───────────────────────
# =============================================================================

@pytest.fixture
def flask_app():
    """Create a Flask test app with all AI Dev 2 routes registered."""
    os.environ["GROQ_API_KEY"] = "gsk_test_key_for_testing"

    from flask import Flask
    app = Flask(__name__)

    from routes.categorise    import categorise_bp
    from routes.health        import health_bp
    from routes.report_async  import report_async_bp

    app.register_blueprint(categorise_bp)
    app.register_blueprint(health_bp)
    app.register_blueprint(report_async_bp)

    app.config["TESTING"] = True
    return app


class TestRoutes:

    def test_health_returns_200(self, flask_app):
        """GET /health returns 200 with status field."""
        with flask_app.test_client() as c:
            r = c.get("/health")
            assert r.status_code == 200
            data = json.loads(r.data)
            assert "status" in data

    def test_categorise_missing_text_returns_400(self, flask_app):
        """POST /categorise without 'text' returns 400."""
        with flask_app.test_client() as c:
            r = c.post("/categorise", json={})
            assert r.status_code == 400

    def test_categorise_empty_text_returns_400(self, flask_app):
        """POST /categorise with empty 'text' returns 400."""
        with flask_app.test_client() as c:
            r = c.post("/categorise", json={"text": "   "})
            assert r.status_code == 400

    def test_categorise_returns_fallback_when_groq_fails(self, flask_app):
        """POST /categorise returns is_fallback:true when Groq is unavailable."""
        with patch("routes.categorise.client") as mock_client:
            mock_client.call_for_json.return_value = None
            with flask_app.test_client() as c:
                r = c.post("/categorise", json={"text": "test compliance item"})
                assert r.status_code == 200
                data = json.loads(r.data)
                assert data["meta"]["is_fallback"] is True

    def test_report_async_returns_job_id(self, flask_app):
        """POST /generate-report-async returns a job_id immediately."""
        with flask_app.test_client() as c:
            r = c.post("/generate-report-async", json={
                "items": [{"title": "Test", "category": "Data Storage",
                           "status": "Open", "score": 5}],
                "organisation": "Test Corp"
            })
            assert r.status_code == 202
            data = json.loads(r.data)
            assert "job_id"  in data
            assert data["status"] == "pending"

    def test_report_status_not_found(self, flask_app):
        """GET /report-status/invalid returns 404."""
        with flask_app.test_client() as c:
            r = c.get("/report-status/nonexistent-job-id")
            assert r.status_code == 404
