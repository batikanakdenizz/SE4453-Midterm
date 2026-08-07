from flask import Blueprint, jsonify

from app.core.db import get_connection

health_bp = Blueprint("health", __name__)


@health_bp.route("/health")
def health():
    """Liveness probe.

    Deliberately reaches no external dependency: it answers whether this
    process can serve requests, not whether the database happens to be up.
    An App Service health check pointed here will not recycle the instance
    because PostgreSQL is unavailable.
    """
    return jsonify({"status": "ok"})


@health_bp.route("/hello")
def hello():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT version();")
            version = cur.fetchone()[0]
    return jsonify({
        "message": "Hello from Azure App Service!",
        "postgres_version": version,
    })
