"""Reconcile a partner claim file against the company's own records."""
import argparse
import csv
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from .parse import parse_claim
from .policy import decide

OUT_COLUMNS = ["order_id", "claim_type", "verdict", "approved_vnd", "reason"]


def load(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def reconcile(raw_claims, orders, ledger):
    by_id = {o["order_id"]: o for o in orders}
    remitted = defaultdict(int)
    for r in ledger:
        remitted[r["order_id"]] += int(r["remitted_vnd"])
    parsed = [(raw, parse_claim(raw)) for raw in raw_claims]
    parsed.sort(key=lambda p: (p[1]["filed_on"] or date.max, p[1]["claim_no"]))
    seen, out = {}, []
    for raw, c in parsed:
        verdict, approved, reason = decide(c, by_id.get(c["order_id"]), remitted[c["order_id"]], seen)
        out.append({**raw, "order_id": c["order_id"] or "", "claim_type": c["type"] or "",
                    "claimed_vnd": c["claimed_vnd"] if c["claimed_vnd"] is not None else "",
                    "verdict": verdict, "approved_vnd": approved, "reason": reason})
    return out


def report(rows):
    n = len(rows)
    claimed = sum(r["claimed_vnd"] or 0 for r in rows)
    approved = sum(r["approved_vnd"] for r in rows)
    v = Counter(r["verdict"] for r in rows)
    lines = [
        "# Claim reconciliation",
        "",
        f"Claims: {n}. Claimed: {claimed:,} VND. Approved: {approved:,} VND ({approved / claimed:.1%} of claimed).",
        "",
        "| Verdict | Claims |",
        "|---|---:|",
    ]
    lines += [f"| {k} | {v[k]} |" for k in ("approve", "partial", "reject", "needs_review") if v[k]]
    lines += ["", "| Claim type | Claims | Claimed (VND) | Approved (VND) |", "|---|---:|---:|---:|"]
    by = defaultdict(lambda: [0, 0, 0])
    for r in rows:
        b = by[r["claim_type"] or "(type not recognised)"]
        b[0] += 1
        b[1] += r["claimed_vnd"] or 0
        b[2] += r["approved_vnd"]
    for k, (c, cl, ap) in sorted(by.items(), key=lambda kv: -kv[1][1]):
        lines.append(f"| {k} | {c} | {cl:,} | {ap:,} |")
    review = [r for r in rows if r["verdict"] == "needs_review"]
    if review:
        lines += ["", "## Held for a person", ""]
        lines += [f"- {r['Claim No']}: {r['reason']}" for r in review]
    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="data")
    p.add_argument("--out", default="output")
    a = p.parse_args()
    d = Path(a.data)
    rows = reconcile(load(d / "partner_claims.csv"), load(d / "orders.csv"), load(d / "remittance.csv"))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "reconciled.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (out / "report.md").write_text(report(rows))
    print((out / "report.md").read_text())


if __name__ == "__main__":
    main()
