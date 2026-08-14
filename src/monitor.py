"""
monitor.py
Core monitoring logic: collects system metrics (CPU, memory, disk),
evaluates them against configurable thresholds, stores results in
SQLite, and logs alerts when thresholds are breached.

Usage:
    python src/monitor.py                # single check
    python src/monitor.py --loop 60      # check every 60 seconds
"""

import argparse
import logging
import time
from datetime import datetime, timezone

import psutil

import config
import db
import notifier

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("sys-health-monitor")

# Thresholds come from config.py (environment-variable driven), so
# they can be changed without editing source.
THRESHOLDS = config.THRESHOLDS


def collect_metrics() -> dict:
    """Gather a single snapshot of system health."""
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "cpu_percent": psutil.cpu_percent(interval=1),
        "memory_percent": psutil.virtual_memory().percent,
        "disk_percent": psutil.disk_usage("/").percent,
    }


def evaluate_thresholds(metrics: dict) -> list:
    """
    Compare metrics against THRESHOLDS.
    Returns a list of breach dicts (empty if everything is healthy).
    """
    breaches = []
    for key, limit in THRESHOLDS.items():
        value = metrics[key]
        if value >= limit:
            breaches.append({
                "metric_name": key,
                "metric_value": value,
                "threshold": limit,
                "message": f"{key} at {value:.1f}% exceeds threshold "
                           f"of {limit:.1f}%",
            })
    return breaches


def run_check() -> dict:
    """Run one full check: collect -> evaluate -> persist -> alert."""
    metrics = collect_metrics()
    breaches = evaluate_thresholds(metrics)
    status = "ALERT" if breaches else "OK"

    db.insert_metric(
        timestamp=metrics["timestamp"],
        cpu=metrics["cpu_percent"],
        memory=metrics["memory_percent"],
        disk=metrics["disk_percent"],
        status=status,
    )

    if breaches:
        for breach in breaches:
            logger.warning("ALERT: %s", breach["message"])
            db.insert_alert(timestamp=metrics["timestamp"], **breach)
            notifier.send_alert(breach)
    else:
        logger.info(
            "OK — CPU: %.1f%% | Memory: %.1f%% | Disk: %.1f%%",
            metrics["cpu_percent"], metrics["memory_percent"],
            metrics["disk_percent"],
        )

    return {"metrics": metrics, "breaches": breaches, "status": status}


def main():
    parser = argparse.ArgumentParser(description="System Health Monitor")
    parser.add_argument(
        "--loop", type=int, default=0,
        help="Repeat check every N seconds (0 = run once and exit)",
    )
    args = parser.parse_args()

    db.init_db()
    logger.info("System Health Monitor started.")

    if args.loop <= 0:
        run_check()
        return

    try:
        while True:
            run_check()
            time.sleep(args.loop)
    except KeyboardInterrupt:
        logger.info("Monitor stopped by user.")


if __name__ == "__main__":
    main()
