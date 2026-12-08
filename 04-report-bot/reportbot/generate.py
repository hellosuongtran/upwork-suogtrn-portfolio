"""Ninety days of synthetic Swiftdrop delivery numbers per district, with a few
known incidents injected. incidents.csv lists them so the alerting can be scored."""
import argparse
import csv
import math
import random
from datetime import date, timedelta
from pathlib import Path

DISTRICTS = {"District 1": 260, "District 3": 190, "District 7": 230, "Binh Thanh": 240, "Tan Binh": 210, "Thu Duc": 280}
WEEKDAY = [1.08, 1.03, 1.0, 1.0, 1.05, 0.95, 0.78]  # Mon..Sun
END = date(2026, 11, 30)
DAYS = 90

# (days before END, district, metric, change)
INCIDENTS = [
    (48, "District 7", "failed_rate", 0.09),
    (55, "ALL", "orders", -0.30),
    (41, "Binh Thanh", "on_time_rate", -0.14),
    (26, "Thu Duc", "avg_delivery_min", 22),
    (12, "District 1", "orders", -0.45),
    (0, "District 7", "failed_rate", 0.08),
]


def build(seed):
    rng = random.Random(seed)
    rows, incidents = [], []
    start = END - timedelta(days=DAYS - 1)
    for k in range(DAYS):
        day = start + timedelta(days=k)
        ago = (END - day).days
        for dist, base in DISTRICTS.items():
            orders = base * WEEKDAY[day.weekday()] * (1 + 0.002 * k) * rng.gauss(1, 0.04)
            failed = max(0.005, rng.gauss(0.03, 0.004))
            on_time = min(0.99, rng.gauss(0.93, 0.012))
            minutes = rng.gauss(48, 2.0)
            for back, d, metric, change in INCIDENTS:
                if back == ago and d in (dist, "ALL"):
                    if metric == "orders":
                        orders *= 1 + change
                    elif metric == "failed_rate":
                        failed += change
                    elif metric == "on_time_rate":
                        on_time += change
                    else:
                        minutes += change
            n = int(round(orders))
            rows.append({
                "date": day.isoformat(), "district": dist, "orders": n,
                "failed": int(round(n * failed)), "on_time": int(round(n * on_time)),
                "avg_delivery_min": round(minutes, 1),
            })
    for back, d, metric, change in INCIDENTS:
        incidents.append({"date": (END - timedelta(days=back)).isoformat(), "scope": d, "metric": metric})
    return rows, incidents


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=11)
    p.add_argument("--out", default="data")
    a = p.parse_args()
    rows, incidents = build(a.seed)
    write_csv(Path(a.out) / "daily.csv", rows)
    write_csv(Path(a.out) / "incidents.csv", incidents)
    print(f"wrote {len(rows)} district-days and {len(incidents)} incidents to {a.out}/")


if __name__ == "__main__":
    main()
