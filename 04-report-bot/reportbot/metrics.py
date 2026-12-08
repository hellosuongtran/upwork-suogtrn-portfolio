"""Daily KPIs for the whole city and per district, and the check that decides
whether a number moved enough to mention."""
import statistics
from datetime import date
from collections import defaultdict

METRICS = ["orders", "failed_rate", "on_time_rate", "avg_delivery_min"]
LABEL = {"orders": "Orders", "failed_rate": "Failed deliveries", "on_time_rate": "On time", "avg_delivery_min": "Avg delivery time"}
# smallest change worth a message, whatever the statistics say
MATERIAL = {"orders": 0.15, "failed_rate": 0.02, "on_time_rate": 0.04, "avg_delivery_min": 8.0}
Z_ALERT = 4.0
# a floor on the spread, so four quiet weeks cannot make a normal wobble look extreme
SPREAD_FLOOR = {"orders": 0.05, "failed_rate": 0.005, "on_time_rate": 0.01, "avg_delivery_min": 1.5}
HISTORY = 28


def kpis(rows):
    """{(date, scope): {metric: value}} with scope 'ALL' for the city."""
    acc = defaultdict(lambda: {"orders": 0, "failed": 0, "on_time": 0, "minutes": 0.0})
    for r in rows:
        for scope in ("ALL", r["district"]):
            a = acc[(r["date"], scope)]
            n = int(r["orders"])
            a["orders"] += n
            a["failed"] += int(r["failed"])
            a["on_time"] += int(r["on_time"])
            a["minutes"] += n * float(r["avg_delivery_min"])
    out = {}
    for key, a in acc.items():
        n = a["orders"]
        if n == 0:  # no orders at all: rates read as zero, and the order drop is flagged
            out[key] = {"orders": 0, "failed_rate": 0.0, "on_time_rate": 0.0, "avg_delivery_min": 0.0}
            continue
        out[key] = {"orders": n, "failed_rate": a["failed"] / n, "on_time_rate": a["on_time"] / n,
                    "avg_delivery_min": a["minutes"] / n}
    return out


def baseline(series, day, metric):
    """Values to compare with: the same weekday of the last 4 weeks for orders, which follow
    a weekly pattern; the last 28 days for the rates and times, which do not."""
    before = sorted(d for d in series if d < day)
    if metric == "orders":
        wd = date.fromisoformat(day).weekday()
        before = [d for d in before if date.fromisoformat(d).weekday() == wd][-4:]
    else:
        before = before[-HISTORY:]
    return [series[d] for d in before]


def check(value, history, metric):
    """Return (moved, expected, robust z). Orders compare as a ratio, the rest as a difference."""
    if len(history) < 4:
        return False, None, 0.0
    med = statistics.median(history)
    mad = statistics.median(abs(h - med) for h in history) * 1.4826
    floor = SPREAD_FLOOR[metric] * med if metric == "orders" else SPREAD_FLOOR[metric]
    mad = max(mad, floor)
    z = (value - med) / mad
    change = (value - med) / med if metric == "orders" else value - med
    if metric == "on_time_rate":
        material = change <= -MATERIAL[metric]
    elif metric == "orders":
        material = abs(change) >= MATERIAL[metric]
    else:
        material = change >= MATERIAL[metric]
    return abs(z) >= Z_ALERT and material, med, z


def alerts(table, day):
    found = []
    scopes = sorted({s for d, s in table if d == day}, key=lambda s: (s != "ALL", s))
    for scope in scopes:
        for metric in METRICS:
            series = {d: v[metric] for (d, s), v in table.items() if s == scope}
            moved, expected, z = check(series[day], baseline(series, day, metric), metric)
            if moved:
                found.append({"scope": scope, "metric": metric, "value": series[day], "expected": expected, "z": z})
    return found
