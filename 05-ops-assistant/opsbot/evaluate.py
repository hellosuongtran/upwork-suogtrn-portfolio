"""Score the offline brain on written question sets, and check every number it reports
against a second, independent computation in plain Python.

dev.jsonl was used while building the router. holdout.jsonl was written before the router
first ran and is scored as it is, without changing the router afterwards.
"""
import argparse
import json
import time
from collections import Counter
from datetime import date
from pathlib import Path

from .ask import today_for
from .catalog import connect, run
from .answer import reply
from .router import route


def load(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def py_value(orders, metric, start, end, district=None):
    rows = [o for o in orders if start <= o["created_date"] <= end and (district is None or o["district"] == district)]
    d = [o for o in rows if o["status"] == "delivered"]
    f = [o for o in rows if o["status"] == "failed"]
    if metric == "orders":
        return len(rows)
    if metric == "delivered":
        return len(d)
    if metric == "failed":
        return len(f)
    if metric == "cancelled":
        return sum(o["status"] == "cancelled" for o in rows)
    if metric == "failed_rate":
        return len(f) / (len(d) + len(f)) if d or f else None
    if metric == "on_time_rate":
        return sum(o["on_time"] == 1 for o in d) / len(d) if d else None
    if metric == "late":
        return sum(o["on_time"] == 0 for o in d)
    if metric == "late_rate":
        return sum(o["on_time"] == 0 for o in d) / len(d) if d else None
    if metric == "avg_delivery_min":
        return sum(o["delivery_min"] for o in d) / len(d) if d else None
    if metric == "cod_collected":
        return sum(o["cod_vnd"] for o in d)
    if metric == "active_drivers":
        return len({o["driver_id"] for o in d})
    raise ValueError(metric)


def same(a, b):
    if a is None or b is None:
        return a is b
    return abs(a - b) <= 1e-9 * max(1, abs(b))


def cross_check(con, orders, tool, args):
    """True when the catalog's SQL and the plain-Python computation agree."""
    res = run(con, tool, args)
    if tool == "metric_total":
        return same(res["value"], py_value(orders, args["metric"], res["start"], res["end"], args.get("district")))
    if tool == "compare_periods":
        return all(same(res[k]["value"], py_value(orders, args["metric"], res[k]["start"], res[k]["end"],
                                                  args.get("district"))) for k in ("a", "b"))
    if tool == "metric_breakdown":
        key = {"district": "district", "day": "created_date", "driver": "driver_id"}[args["group_by"]]
        for r in res["rows"]:
            sub = [o for o in orders if o[key] == r["key"]]
            if not same(r["value"], py_value(sub, args["metric"], res["start"], res["end"], args.get("district"))):
                return False
        return True
    if tool == "order_status":
        o = next((o for o in orders if o["order_id"] == res["order_id"]), None)
        return (res["order"] or {}).get("status") == (o or {}).get("status")
    return False


def score(con, orders, items, today):
    tally, misses, checked, agree = Counter(), [], 0, 0
    for it in items:
        got = route(it["q"], today)
        exp = it["expect"]
        exp_kind = exp if isinstance(exp, str) else "call"
        tally[("expected", exp_kind)] += 1
        ok = got["kind"] == exp_kind and (exp_kind != "call" or (got["tool"], got["args"]) == (exp["tool"], exp["args"]))
        tally[("right", exp_kind)] += ok
        if not ok:
            misses.append((it["q"], exp_kind if exp_kind != "call" else f"{exp['tool']} {exp['args']}",
                           got["kind"] if got["kind"] != "call" else f"{got['tool']} {got['args']}"))
        if got["kind"] == "call":
            try:
                checked += 1
                agree += cross_check(con, orders, got["tool"], got["args"])
            except ValueError:
                checked -= 1  # the catalog refused it (e.g. no data for August); nothing to compare
    return tally, misses, checked, agree


def table(name, tally, misses, checked, agree, n):
    right = sum(v for (k, _), v in tally.items() if k == "right")
    lines = [f"### {name}: {right} of {n} handled as expected", "",
             "| Expected | Questions | Handled as expected |", "|---|---:|---:|"]
    for kind in ("call", "clarify", "refuse"):
        lines.append(f"| {dict(call='answer with a query', clarify='ask back', refuse='decline')[kind]} | "
                     f"{tally[('expected', kind)]} | {tally[('right', kind)]} |")
    wrong = [m for m in misses if m[2] not in ("clarify", "refuse")]
    lines += ["", f"Misses: {len(misses)}, of which {len(wrong)} gave a wrong answer and "
              f"{len(misses) - len(wrong)} asked back or declined where an answer was possible.",
              "", f"Numbers re-computed in plain Python: {agree} of {checked} queries agree.", ""]
    if misses:
        lines += ["| Question | Expected | Got | Kind of miss |", "|---|---|---|---|"]
        lines += [f"| {q} | `{e}` | `{g}` | {'wrong answer' if (q, e, g) in wrong else 'safe'} |" for q, e, g in misses]
        lines.append("")
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--db", default="data/ops.db")
    p.add_argument("--out", default="results/score.md")
    p.add_argument("--sets", nargs="+", default=["dev", "holdout"])
    a = p.parse_args()
    con = connect(a.db)
    today = today_for(con)
    cur = con.execute("SELECT order_id, created_date, district, driver_id, status, on_time, delivery_min, cod_vnd FROM orders")
    cols = [c[0] for c in cur.description]
    orders = [dict(zip(cols, r)) for r in cur]
    parts = [f"# Ops assistant: offline brain scored\n\nToday = {today} (data through "
             f"{date.fromordinal(today.toordinal() - 1)}).\n\n"
             "The holdout was scored blind once, before any fix: see holdout_at_freeze.md. The router was then "
             "changed for all four misses it found and again after review, so the holdout score below is no longer "
             "a blind test. The plain-Python check re-computes each value for the arguments the router chose; it "
             "does not check that the router chose the right query, nor the order or cut-off of a ranking.\n"]
    for name in a.sets:
        items = load(f"questions/{name}.jsonl")
        t0 = time.perf_counter()
        for it in items:
            reply(con, route(it["q"], today))
        ms = 1000 * (time.perf_counter() - t0) / len(items)
        res = score(con, orders, items, today)
        parts.append(table(name, *res, len(items)) + f"Time per question (route, query, reply): {ms:.0f} ms.\n")
        print(parts[-1])
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text("\n".join(parts))
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
