# =============================================================================
# app.py — Flask entry point
# AI Developer 2 — registers all routes owned by AI Dev 2
# =============================================================================

import os
from dotenv import load_dotenv
load_dotenv()

from flask import Flask, jsonify

app = Flask(__name__)

# ── Register AI Developer 2 blueprints ───────────────────────────────────────
from routes.categorise    import categorise_bp
from routes.generate_report import generate_report_bp
from routes.report_async  import report_async_bp
from routes.health        import health_bp
from routes.query         import query_bp

app.register_blueprint(categorise_bp)
app.register_blueprint(generate_report_bp)
app.register_blueprint(report_async_bp)
app.register_blueprint(health_bp)
app.register_blueprint(query_bp)


@app.route("/")
def index():
    return jsonify({
        "service": "DPDP AI Service",
        "endpoints": [
            "POST /categorise",
            "POST /generate-report",
            "POST /generate-report-async",
            "GET  /report-status/<job_id>",
            "POST /query",
            "GET  /health"
        ]
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
