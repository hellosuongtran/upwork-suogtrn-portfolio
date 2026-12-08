"""Run the alert check on every day with enough history and score it against the
injected incidents: how many were caught, and how many alerts were noise."""
import argparse
import csv
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from .metrics import HISTORY, alerts, kpis


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="data")
    p.add_argument("--out", default="output/backtest.md")
    a = p.parse_args()
    with open(Path(a.data) / "daily.csv", newline="") as f:
        table = kpis(list(csv.DictReader(f)))
    with open(Path(a.data) / "incidents.csv", newline="") as f:
        incidents = list(csv.DictReader(f))
    days = sorted({d for d, _ in table})
    scored = days[HISTORY:]
    raised = {(d, x["scope"], x["metric"]) for d in scored for x in alerts(table, d)}
    truth = {(i["date"], i["scope"], i["metric"]) for i in incidents if i["date"] in scored}
    caught = truth & raised
    noise = raised - truth
    # an incident on the whole city also moves each district: count those as explained, not noise
    city = {(d, m) for d, s, m in truth if s == "ALL"}
    explained = {x for x in noise if (x[0], x[2]) in city}
    noise -= explained
    alert_days = {d for d, _, _ in raised}
    lines = [
        "# Alert backtest",
        "",
        f"Days scored: {len(scored)} ({scored[0]} to {scored[-1]}), 7 scopes (city and 6 districts) × 4 metrics.",
        "",
        "| Measure | Value |",
        "|---|---:|",
        f"| Incidents caught | {len(caught)} of {len(truth)} |",
        f"| Alerts that match an incident | {len(caught) + len(explained)} |",
        f"| Alerts with no incident behind them | {len(noise)} |",
        f"| Days with any alert | {len(alert_days)} of {len(scored)} |",
        "",
        "| Incident | Caught |",
        "|---|---|",
    ]
    lines += [f"| {d} · {s} · {m} | {'yes' if (d, s, m) in raised else 'no'} |" for d, s, m in sorted(truth)]
    if noise:
        lines += ["", "Alerts with no incident behind them:", ""]
        lines += [f"- {d} · {s} · {m}" for d, s, m in sorted(noise)]
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
