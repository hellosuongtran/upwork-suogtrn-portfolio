"""Score a reconciliation run against the scenario labels."""
import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path


def load(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", default="output/reconciled.csv")
    p.add_argument("--labels", default="data/labels.csv")
    p.add_argument("--out", default="output/score.md")
    a = p.parse_args()
    got = {r["Claim No"]: r for r in load(a.run)}
    labels = load(a.labels)
    n = len(labels)
    verdict_ok = amount_ok = 0
    exp_total = got_total = 0
    per = defaultdict(lambda: [0, 0])
    conf = Counter()
    for l in labels:
        g = got[l["claim_no"]]
        v_ok = g["verdict"] == l["expected"]
        a_ok = int(g["approved_vnd"]) == int(l["expected_vnd"])
        verdict_ok += v_ok
        amount_ok += v_ok and a_ok
        exp_total += int(l["expected_vnd"])
        got_total += int(g["approved_vnd"])
        per[l["scenario"]][0] += 1
        per[l["scenario"]][1] += v_ok and a_ok
        conf[(l["expected"], g["verdict"])] += 1
    kinds = ["approve", "partial", "reject", "needs_review"]
    lines = [
        "# Reconciliation score against scenario labels",
        "",
        "| Measure | Value |",
        "|---|---:|",
        f"| Claims | {n} |",
        f"| Right verdict | {verdict_ok} of {n} ({verdict_ok / n:.1%}) |",
        f"| Right verdict and right amount | {amount_ok} of {n} ({amount_ok / n:.1%}) |",
        f"| Expected payout (VND) | {exp_total:,} |",
        f"| Payout from this run (VND) | {got_total:,} |",
        "",
        "| Expected \\ Got | " + " | ".join(kinds) + " |",
        "|---|" + "---:|" * len(kinds),
    ]
    lines += [f"| {e} | " + " | ".join(str(conf[(e, g)]) for g in kinds) + " |" for e in kinds]
    lines += ["", "| Scenario | Claims | Fully right |", "|---|---:|---:|"]
    for s, (c, ok) in sorted(per.items(), key=lambda kv: -kv[1][0]):
        lines.append(f"| {s} | {c} | {ok} ({ok / c:.0%}) |")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
