#!/usr/bin/env bash
#
# setup_fedora.sh
# Run once to install the System Health Monitor as two systemd --user
# services on your Fedora laptop. No root required -- everything lives
# under your own home directory and runs as your own user.
#
# Usage (from the repo root):
#   bash deploy/setup_fedora.sh
#
set -euo pipefail

APP_DIR="${HOME}/.local/share/sys-health-monitor"
CONFIG_DIR="${HOME}/.config/sys-health-monitor"
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SYSTEMD_USER_DIR="${HOME}/.config/systemd/user"

echo ">> Checking dependencies..."
if ! command -v python3 >/dev/null 2>&1; then
    echo "python3 not found. Install it with: sudo dnf install python3" >&2
    exit 1
fi
if ! command -v notify-send >/dev/null 2>&1; then
    echo "   Note: notify-send not found -- desktop alerts won't show."
    echo "   Install it with: sudo dnf install libnotify"
fi

echo ">> Copying application to ${APP_DIR}..."
mkdir -p "${APP_DIR}"
cp -r "${REPO_DIR}/src" "${APP_DIR}/"
cp "${REPO_DIR}/requirements.txt" "${APP_DIR}/"
mkdir -p "${APP_DIR}/data"

echo ">> Creating virtualenv and installing dependencies..."
python3 -m venv "${APP_DIR}/venv"
"${APP_DIR}/venv/bin/pip" install --upgrade pip -q
"${APP_DIR}/venv/bin/pip" install -r "${APP_DIR}/requirements.txt" -q

echo ">> Setting up config..."
mkdir -p "${CONFIG_DIR}"
if [ ! -f "${CONFIG_DIR}/monitor.env" ]; then
    cp "${REPO_DIR}/deploy/monitor.env.example" "${CONFIG_DIR}/monitor.env"
    echo "   Wrote default config to ${CONFIG_DIR}/monitor.env"
    echo "   Edit it to change thresholds or disable notifications."
fi

# The service files use SHM_DB_PATH indirectly via monitor.env, but
# they don't set it themselves -- default it here so metrics land
# under the app dir rather than wherever the service happens to start.
if ! grep -q SHM_DB_PATH "${CONFIG_DIR}/monitor.env"; then
    echo "SHM_DB_PATH=${APP_DIR}/data/metrics.db" >> "${CONFIG_DIR}/monitor.env"
fi

echo ">> Installing systemd --user units..."
mkdir -p "${SYSTEMD_USER_DIR}"
cp "${REPO_DIR}/deploy/sys-health-monitor.service" "${SYSTEMD_USER_DIR}/"
cp "${REPO_DIR}/deploy/sys-health-monitor-api.service" "${SYSTEMD_USER_DIR}/"

systemctl --user daemon-reload
systemctl --user enable --now sys-health-monitor.service
systemctl --user enable --now sys-health-monitor-api.service

# Lets the user service keep running after you log out of the
# graphical session (optional but usually what you want for a
# laptop monitor you check later via the API).
if command -v loginctl >/dev/null 2>&1; then
    loginctl enable-linger "$(whoami)" 2>/dev/null || true
fi

echo ""
echo ">> Done. Check status with:"
echo "   systemctl --user status sys-health-monitor"
echo "   systemctl --user status sys-health-monitor-api"
echo "   curl http://127.0.0.1:5000/health"
echo "   journalctl --user -u sys-health-monitor -f"
