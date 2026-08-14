# System Health Monitor

A lightweight background service that watches your own laptop's CPU,
memory, and disk usage, stores a history in a local SQL database, pops
a native desktop notification when something crosses a threshold, and
exposes a small local API so you can check its status from the
terminal or a browser.

Built as a hands-on project to practice the core skills behind a
DevOps role -- Linux system monitoring, scripting, relational
databases, and running something as a proper background service --
using my own Fedora laptop as the target instead of a cloud server.

## Why this project

Desktop environments already show you a live CPU graph, but they don't
keep history, and they don't tell you *when* something crossed a line
while you weren't looking. This runs continuously as a systemd user
service, keeps a record in SQLite, and fires a real desktop
notification the moment something actually needs attention -- the
same pattern server-side monitoring agents use, just pointed at your
own machine.

## Features

- **Metric collection** -- CPU, memory, and disk usage via `psutil`
- **SQL storage** -- SQLite, with a schema that maps directly onto
  Postgres/MySQL/Oracle if this ever needed a bigger database
- **Threshold-based alerting**, configurable via environment variables
- **Native desktop notifications** via `notify-send` (works on KDE
  Plasma, GNOME, and most Linux desktops) -- disabled cleanly if the
  binary isn't installed, never crashes the monitor
- **Local health-check API** (Flask + gunicorn, bound to
  `127.0.0.1` only) -- `/health`, `/status`, `/metrics/recent`,
  `/alerts` as JSON
- **Runs as a systemd `--user` service** -- no root, no `/opt`,
  starts automatically and restarts on failure
- **Continuous Integration** -- every push is linted and tested via
  GitHub Actions
- **20 unit tests** covering the database layer, threshold logic,
  config overrides, the notifier's failure modes, and every API
  endpoint

## Architecture

```
                 +--------------+
                 |  monitor.py  |  collects CPU / memory / disk (psutil)
                 +------+-------+
                        |
                 +------v-------+        +---------------+
                 |  evaluate    |------->|  notifier.py  |  (notify-send,
                 |  thresholds  |        |               |   opt-in)
                 +------+-------+        +---------------+
                        |
                 +------v-------+
                 |    db.py     |  SQLite: metrics + alerts
                 +------+-------+
                        |
           +------------+------------+
           |                         |
   +-------v------+          +-------v--------+
   |  report.py    |          |    api.py      |  Flask + gunicorn
   |  (CLI report) |          |  127.0.0.1:5000|
   +---------------+          +----------------+

  systemd --user units keep monitor.py and the API running in the
  background, restarting automatically if either crashes.
```

## Getting started

```bash
git clone https://github.com/<your-username>/sys-health-monitor.git
cd sys-health-monitor
pip install -r requirements.txt

python src/monitor.py                # single check
python src/monitor.py --loop 60      # continuous, every 60s
python src/report.py                 # CLI summary
pytest tests/ -v                     # 20 tests
```

## Running it as a background service (Fedora)

```bash
sudo dnf install libnotify   # for desktop notifications, if not already present
bash deploy/setup_fedora.sh
```

This creates a virtualenv under `~/.local/share/sys-health-monitor`,
writes a default config to
`~/.config/sys-health-monitor/monitor.env`, and installs two
`systemd --user` services: one running the monitor loop, one serving
the local API.

Check on it:
```bash
systemctl --user status sys-health-monitor
systemctl --user status sys-health-monitor-api
curl http://127.0.0.1:5000/health
curl http://127.0.0.1:5000/status
journalctl --user -u sys-health-monitor -f    # live logs
```

Change thresholds or turn off notifications by editing
`~/.config/sys-health-monitor/monitor.env`, then:
```bash
systemctl --user restart sys-health-monitor
```

## Configuration

Every setting is an environment variable, read from
`~/.config/sys-health-monitor/monitor.env` when running as a service
(see `deploy/monitor.env.example`):

| Variable                      | Default       | Meaning                          |
|--------------------------------|---------------|-----------------------------------|
| `SHM_CPU_THRESHOLD`             | `85`           | CPU % that triggers an alert      |
| `SHM_MEMORY_THRESHOLD`          | `85`           | Memory % that triggers an alert   |
| `SHM_DISK_THRESHOLD`            | `90`           | Disk % that triggers an alert     |
| `SHM_ENABLE_NOTIFICATIONS`      | `true`         | Desktop notifications on/off      |
| `SHM_DB_PATH`                    | `data/metrics.db` | Where the SQLite file lives    |
| `SHM_API_HOST` / `SHM_API_PORT`  | `127.0.0.1:5000` | Local API bind address        |

## Tech stack

| Area              | Tool                    |
|-------------------|--------------------------|
| Language           | Python 3.10+            |
| Database           | SQLite (RDBMS)          |
| Web framework      | Flask + gunicorn        |
| Testing            | pytest (20 tests)       |
| Linting            | flake8                  |
| Background service | systemd (`--user`)      |
| Desktop alerts     | notify-send / libnotify |
| System monitoring  | psutil                  |

## Bugs found and fixed while building this

- **Mutable default-argument binding**: `db_path: Path = DB_PATH`
  defaults were evaluated once at import time, so overriding the DB
  path (via env var or in tests) silently did nothing. Fixed by
  defaulting to `None` and resolving at call time.
- **Missing table on WSGI import**: `db.init_db()` only ran inside
  `if __name__ == "__main__"`, so gunicorn importing `api:app`
  directly never created the schema -- every request 500'd on first
  run. Fixed by moving initialization to module import time.

## What I'd extend next

- A small local dashboard (chart of CPU/memory/disk over time) served
  from the existing API instead of raw JSON
- Per-process breakdown (which process is actually eating CPU/memory)
  using `psutil.process_iter()`
- A KDE Plasma widget/applet that reads straight from `/status`
  instead of a generic notification
- Weekly summary notification ("your laptop hit the CPU threshold 4
  times this week")

## Project structure

```
sys-health-monitor/
|-- src/
|   |-- monitor.py          # collection + alerting logic
|   |-- db.py                # SQLite schema + queries
|   |-- report.py            # CLI reporting
|   |-- config.py            # environment-driven settings
|   |-- notifier.py          # desktop notifications (notify-send)
|   `-- api.py                # Flask health-check API
|-- tests/
|   `-- test_monitor.py      # 20 unit tests
|-- deploy/
|   |-- sys-health-monitor.service        # systemd --user unit: monitor
|   |-- sys-health-monitor-api.service    # systemd --user unit: API
|   |-- setup_fedora.sh                     # one-shot local installer
|   `-- monitor.env.example                  # config template
|-- .github/workflows/
|   `-- ci.yml                # lint + test
|-- requirements.txt
`-- README.md
```
