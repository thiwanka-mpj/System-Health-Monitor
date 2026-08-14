"""
report.py
Generates a human-readable summary from the metrics database.
Demonstrates querying/aggregating data with SQL for a practical purpose,
rather than just storing it.

Usage:
    python src/report.py
"""

import db


def print_report():
    db.init_db()
    recent = db.get_recent_metrics(limit=10)
    alerts = db.get_all_alerts()
    averages = db.get_average_usage()

    print("=" * 50)
    print("SYSTEM HEALTH REPORT")
    print("=" * 50)

    if averages.get("avg_cpu") is not None:
        print(f"\nAverage CPU usage:    {averages['avg_cpu']:.1f}%")
        print(f"Average Memory usage: {averages['avg_memory']:.1f}%")
        print(f"Average Disk usage:   {averages['avg_disk']:.1f}%")
    else:
        print("\nNo metrics recorded yet. Run monitor.py first.")

    print(f"\nTotal alerts triggered: {len(alerts)}")
    if alerts:
        print("\nMost recent alerts:")
        for alert in alerts[:5]:
            print(f"  [{alert['timestamp']}] {alert['message']}")

    print("\nLast 10 readings:")
    for row in recent:
        print(f"  [{row['timestamp']}] CPU {row['cpu_percent']:.1f}% | "
              f"Mem {row['memory_percent']:.1f}% | "
              f"Disk {row['disk_percent']:.1f}% | {row['status']}")

    print("=" * 50)


if __name__ == "__main__":
    print_report()
