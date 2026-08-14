"""
config.py
Centralised, environment-driven configuration (12-factor app style).

Every setting here can be overridden by an environment variable -- so
the same code can run with different thresholds or a different check
interval without editing source, e.g. via a systemd EnvironmentFile.
"""

import os


def _get_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


def _get_bool(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


# --- Alert thresholds -------------------------------------------------
CPU_THRESHOLD = _get_float("SHM_CPU_THRESHOLD", 85.0)
MEMORY_THRESHOLD = _get_float("SHM_MEMORY_THRESHOLD", 85.0)
DISK_THRESHOLD = _get_float("SHM_DISK_THRESHOLD", 90.0)

THRESHOLDS = {
    "cpu_percent": CPU_THRESHOLD,
    "memory_percent": MEMORY_THRESHOLD,
    "disk_percent": DISK_THRESHOLD,
}

# --- Monitoring behaviour ----------------------------------------------
CHECK_INTERVAL_SECONDS = int(os.environ.get("SHM_CHECK_INTERVAL", 60))

# --- Desktop notifications (KDE Plasma / any notify-send-capable DE) ---
ENABLE_DESKTOP_NOTIFICATIONS = _get_bool("SHM_ENABLE_NOTIFICATIONS", True)

# --- API server -- defaults to localhost only, since this is a personal
# laptop tool, not something meant to be reachable from the network -----
API_HOST = os.environ.get("SHM_API_HOST", "127.0.0.1")
API_PORT = int(os.environ.get("SHM_API_PORT", 5000))
