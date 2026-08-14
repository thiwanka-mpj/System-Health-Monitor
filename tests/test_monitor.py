"""
test_monitor.py
Unit tests for db.py, monitor.py, notifier.py, and api.py.
Run with: pytest tests/ -v
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import api  # noqa: E402
import config  # noqa: E402
import db  # noqa: E402
import monitor  # noqa: E402
import notifier  # noqa: E402


@pytest.fixture
def temp_db(tmp_path):
    """Give every test a fresh, isolated SQLite file."""
    db_path = tmp_path / "test_metrics.db"
    db.init_db(db_path)
    return db_path


def test_init_db_creates_tables(temp_db):
    with db.get_connection(temp_db) as conn:
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        table_names = {row["name"] for row in tables}
    assert "metrics" in table_names
    assert "alerts" in table_names


def test_insert_and_retrieve_metric(temp_db):
    db.insert_metric(
        "2026-01-01T00:00:00", 50.0, 60.0, 70.0, db_path=temp_db,
    )
    recent = db.get_recent_metrics(limit=1, db_path=temp_db)
    assert len(recent) == 1
    assert recent[0]["cpu_percent"] == 50.0
    assert recent[0]["status"] == "OK"


def test_insert_and_retrieve_alert(temp_db):
    db.insert_alert(
        "2026-01-01T00:00:00", "cpu_percent", 95.0, 85.0,
        "cpu_percent at 95.0% exceeds threshold of 85.0%",
        db_path=temp_db,
    )
    alerts = db.get_all_alerts(db_path=temp_db)
    assert len(alerts) == 1
    assert alerts[0]["metric_name"] == "cpu_percent"


def test_average_usage_empty_db(temp_db):
    averages = db.get_average_usage(db_path=temp_db)
    assert averages["avg_cpu"] is None


def test_average_usage_with_data(temp_db):
    db.insert_metric("t1", 10.0, 20.0, 30.0, db_path=temp_db)
    db.insert_metric("t2", 30.0, 40.0, 50.0, db_path=temp_db)
    averages = db.get_average_usage(db_path=temp_db)
    assert averages["avg_cpu"] == 20.0
    assert averages["avg_memory"] == 30.0


def test_evaluate_thresholds_no_breach():
    metrics = {"cpu_percent": 10.0, "memory_percent": 20.0,
               "disk_percent": 30.0}
    breaches = monitor.evaluate_thresholds(metrics)
    assert breaches == []


def test_evaluate_thresholds_with_breach():
    metrics = {"cpu_percent": 99.0, "memory_percent": 20.0,
               "disk_percent": 30.0}
    breaches = monitor.evaluate_thresholds(metrics)
    assert len(breaches) == 1
    assert breaches[0]["metric_name"] == "cpu_percent"


def test_evaluate_thresholds_multiple_breaches():
    metrics = {"cpu_percent": 99.0, "memory_percent": 95.0,
               "disk_percent": 30.0}
    breaches = monitor.evaluate_thresholds(metrics)
    assert len(breaches) == 2


def test_collect_metrics_returns_expected_keys():
    metrics = monitor.collect_metrics()
    assert set(metrics.keys()) == {
        "timestamp", "cpu_percent", "memory_percent", "disk_percent"
    }
    assert 0 <= metrics["cpu_percent"] <= 100
    assert 0 <= metrics["memory_percent"] <= 100


def test_config_default_thresholds():
    assert config.CPU_THRESHOLD == 85.0
    assert config.DISK_THRESHOLD == 90.0


def test_config_reads_env_var_override(monkeypatch):
    monkeypatch.setenv("SHM_CPU_THRESHOLD", "50")
    # config module reads env vars at import time, so reload it
    import importlib
    importlib.reload(config)
    assert config.CPU_THRESHOLD == 50.0
    # reload again without the override so later tests aren't affected
    monkeypatch.delenv("SHM_CPU_THRESHOLD", raising=False)
    importlib.reload(config)


def test_config_bool_parsing(monkeypatch):
    monkeypatch.setenv("SHM_ENABLE_NOTIFICATIONS", "false")
    import importlib
    importlib.reload(config)
    assert config.ENABLE_DESKTOP_NOTIFICATIONS is False
    monkeypatch.delenv("SHM_ENABLE_NOTIFICATIONS", raising=False)
    importlib.reload(config)


def test_notifier_disabled_by_default_setting_is_a_noop(monkeypatch):
    """When ENABLE_DESKTOP_NOTIFICATIONS is False, send_alert must not
    attempt to shell out at all."""
    monkeypatch.setattr(
        notifier.config, "ENABLE_DESKTOP_NOTIFICATIONS", False,
    )
    breach = {"metric_name": "cpu_percent", "metric_value": 99.0,
              "threshold": 85.0, "message": "cpu_percent breach"}
    assert notifier.send_alert(breach) is False


def test_notifier_missing_notify_send_does_not_raise(monkeypatch):
    """The core promise of this module: if notify-send isn't installed
    (e.g. running headless over SSH), send_alert must not crash the
    monitor -- it should log and return False."""
    monkeypatch.setattr(
        notifier.config, "ENABLE_DESKTOP_NOTIFICATIONS", True,
    )
    monkeypatch.setattr(notifier, "_has_notify_send", lambda: False)
    breach = {"metric_name": "cpu_percent", "metric_value": 99.0,
              "threshold": 85.0, "message": "cpu_percent breach"}
    assert notifier.send_alert(breach) is False


def test_notifier_calls_notify_send_when_available(monkeypatch):
    """Verify the success path actually invokes notify-send with the
    breach message, using a fake subprocess call."""
    monkeypatch.setattr(
        notifier.config, "ENABLE_DESKTOP_NOTIFICATIONS", True,
    )
    monkeypatch.setattr(notifier, "_has_notify_send", lambda: True)

    calls = {}

    def fake_run(args, check, timeout):
        calls["args"] = args

    monkeypatch.setattr(notifier.subprocess, "run", fake_run)

    breach = {"metric_name": "cpu_percent", "metric_value": 99.0,
              "threshold": 85.0, "message": "cpu_percent at 99.0%..."}
    result = notifier.send_alert(breach)

    assert result is True
    assert "notify-send" in calls["args"]
    assert breach["message"] in calls["args"]


@pytest.fixture
def api_client(monkeypatch, tmp_path):
    """Flask test client backed by an isolated temp database, achieved
    by monkeypatching db's default DB_PATH (api.py always calls db
    functions with their default path, mirroring real usage)."""
    test_db_path = tmp_path / "api_test.db"
    monkeypatch.setattr(db, "DB_PATH", test_db_path)
    db.init_db(test_db_path)
    api.app.config["TESTING"] = True
    return api.app.test_client()


def test_api_health_endpoint(api_client):
    resp = api_client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok"}


def test_api_status_with_no_data(api_client):
    resp = api_client.get("/status")
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "no_data"


def test_api_status_with_data(api_client, monkeypatch, tmp_path):
    test_db_path = tmp_path / "api_test.db"
    db.insert_metric(
        "2026-01-01T00:00:00", 15.0, 25.0, 35.0, db_path=test_db_path,
    )
    resp = api_client.get("/status")
    body = resp.get_json()
    assert body["status"] == "OK"
    assert body["cpu_percent"] == 15.0


def test_api_metrics_recent_limit(api_client, tmp_path):
    test_db_path = tmp_path / "api_test.db"
    for i in range(5):
        db.insert_metric(
            f"t{i}", float(i), float(i), float(i), db_path=test_db_path,
        )
    resp = api_client.get("/metrics/recent?limit=3")
    body = resp.get_json()
    assert body["count"] == 3


def test_api_alerts_endpoint(api_client, tmp_path):
    test_db_path = tmp_path / "api_test.db"
    db.insert_alert(
        "2026-01-01T00:00:00", "cpu_percent", 95.0, 85.0,
        "cpu_percent breach", db_path=test_db_path,
    )
    resp = api_client.get("/alerts")
    body = resp.get_json()
    assert len(body["alerts"]) == 1
