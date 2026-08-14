"""
notifier.py
Sends a native desktop notification (via notify-send, which KDE
Plasma and most Linux desktop environments provide) when a threshold
is breached. This is the local-laptop equivalent of the alerting a
server-side monitor would send to Slack or email -- an interrupt you
actually see, not just a line in a log file.

Design choice: this must never crash the monitor. If notify-send isn't installed, or
there's no desktop session to notify (e.g. running over plain SSH
with no DISPLAY), log a warning and continue silently.
"""

import logging
import shutil
import subprocess

import config

logger = logging.getLogger("sys-health-monitor")

_notify_send_checked = False
_notify_send_available = False


def _has_notify_send() -> bool:
    """Cache the lookup so we don't shell out on every single check."""
    global _notify_send_checked, _notify_send_available
    if not _notify_send_checked:
        _notify_send_available = shutil.which("notify-send") is not None
        _notify_send_checked = True
        if not _notify_send_available:
            logger.warning(
                "notify-send not found; desktop notifications disabled. "
                "On Fedora: sudo dnf install libnotify"
            )
    return _notify_send_available


def send_alert(breach: dict) -> bool:
    """
    Fire a desktop notification for a single threshold breach.
    Returns True if sent, False if skipped/failed (never raises).
    """
    if not config.ENABLE_DESKTOP_NOTIFICATIONS:
        return False

    if not _has_notify_send():
        return False

    title = "System Health Monitor — Alert"
    body = breach["message"]

    try:
        subprocess.run(
            ["notify-send", "--urgency=critical", "--app-name=SysHealthMon",
             title, body],
            check=True,
            timeout=5,
        )
        return True
    except (subprocess.SubprocessError, OSError) as exc:
        logger.warning("Desktop notification failed, continuing: %s", exc)
        return False
