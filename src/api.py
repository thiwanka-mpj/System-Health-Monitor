"""
api.py
A minimal local HTTP API exposing the monitor's latest status. This is
what makes the tool checkable without digging through log files --
curl it from a terminal, or open it in a browser, while it runs in
the background as a systemd service. Bound to 127.0.0.1 by default
since this is a personal laptop tool, not something meant to be
reachable from the network.

Endpoints:
    GET /health          -> 200 OK if the API itself is up
    GET /status           -> latest reading + overall status
    GET /metrics/recent    -> last N readings (?limit=20)
    GET /alerts             -> all alerts raised so far
"""

from flask import Flask, jsonify, request

import config
import db

app = Flask(__name__)

# Must run at import time, not just inside main(). A production WSGI
# server (gunicorn) imports this module and uses the `app` object
# directly -- it never calls main() -- so tables must exist before the
# first request, regardless of how the app was started.
db.init_db()


@app.route("/health")
def health():
    """Liveness check for the API process itself -- always cheap,
    never touches the database. Handy for a quick 'is it running'
    check without going through systemctl."""
    return jsonify({"status": "ok"}), 200


@app.route("/status")
def status():
    """Latest single reading, with an overall OK/ALERT verdict."""
    recent = db.get_recent_metrics(limit=1)
    if not recent:
        return jsonify({
            "status": "no_data",
            "message": "No metrics recorded yet.",
        }), 200
    latest = recent[0]
    return jsonify({
        "status": latest["status"],
        "timestamp": latest["timestamp"],
        "cpu_percent": latest["cpu_percent"],
        "memory_percent": latest["memory_percent"],
        "disk_percent": latest["disk_percent"],
    }), 200


@app.route("/metrics/recent")
def metrics_recent():
    limit = request.args.get("limit", default=20, type=int)
    limit = max(1, min(limit, 200))  # guard against absurd values
    recent = db.get_recent_metrics(limit=limit)
    return jsonify({"count": len(recent), "metrics": recent}), 200


@app.route("/alerts")
def alerts():
    return jsonify({"alerts": db.get_all_alerts()}), 200


def main():
    app.run(host=config.API_HOST, port=config.API_PORT)


if __name__ == "__main__":
    main()
