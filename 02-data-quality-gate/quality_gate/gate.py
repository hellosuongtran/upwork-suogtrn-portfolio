"""Run the quality gate: rules first, AI review for the uncertain rows, then write outputs."""
import argparse
import csv
from collections import Counter
from pathlib import Path

from .reviewer import ClaudeReviewer, OfflineReviewer
from .rules import evaluate

BLOCK_RATE_ALERT = 0.05


def run(rows, reviewer):
    results = evaluate(rows)
    uncertain = [r for r in results if r["outcome"] == "review"]
    decided = reviewer.review(uncertain) if uncertain else {}
    out = []
    for res in results:
        oid = res["row"]["order_id"]
        verdict, source, reason = res["outcome"], "rules", "; ".join(d for _, _, d in res["flags"])
        if verdict == "review":
            if oid in decided:
                verdict, reason = decided[oid]
                source = "ai_review"
            else:
                verdict, source, reason = "pending", "ai_review", "reviewer unavailable; held for a person"
        out.append({
            "order_id": oid,
            "verdict": verdict,
            "decided_by": source,
            "rules": ",".join(rule for _, rule, _ in res["flags"]),
            "reason": reason,
        })
    return out


def summary(verdicts, reviewer_name):
    n = len(verdicts)
    by_verdict = Counter(v["verdict"] for v in verdicts)
    by_rule = Counter(rule for v in verdicts for rule in v["rules"].split(",") if rule)
    ai = sum(v["decided_by"] == "ai_review" for v in verdicts)
    lines = [
        "# Quality gate run",
        "",
        f"Orders checked: {n}. Reviewer: {reviewer_name}. Sent to AI review: {ai} ({ai / n:.1%}).",
        "",
        "| Verdict | Orders | Share |",
        "|---|---:|---:|",
    ]
    lines += [f"| {k} | {by_verdict[k]} | {by_verdict[k] / n:.1%} |" for k in ("pass", "fix", "block", "pending") if by_verdict[k]]
    lines += ["", "| Rule | Orders flagged |", "|---|---:|"]
    lines += [f"| {rule} | {c} |" for rule, c in by_rule.most_common()]
    return "\n".join(lines) + "\n"


def alert(verdicts):
    n = len(verdicts)
    blocked = sum(v["verdict"] == "block" for v in verdicts)
    if blocked / n <= BLOCK_RATE_ALERT:
        return None
    top = Counter(r for v in verdicts if v["verdict"] == "block" for r in v["rules"].split(",") if r).most_common(3)
    causes = ", ".join(f"{r} {c}" for r, c in top)
    return f"Quality gate: {blocked} of {n} orders blocked ({blocked / n:.1%}), above {BLOCK_RATE_ALERT:.0%}. Top causes: {causes}."


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", default="data/orders.csv")
    p.add_argument("--out", default="output")
    p.add_argument("--reviewer", choices=["offline", "claude"], default="offline")
    a = p.parse_args()
    with open(a.input, newline="") as f:
        rows = list(csv.DictReader(f))
    reviewer = ClaudeReviewer() if a.reviewer == "claude" else OfflineReviewer()
    verdicts = run(rows, reviewer)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "verdicts.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(verdicts[0]))
        w.writeheader()
        w.writerows(verdicts)
    (out / "summary.md").write_text(summary(verdicts, reviewer.name))
    msg = alert(verdicts)
    (out / "alert.txt").write_text(msg or "")
    print((out / "summary.md").read_text())
    if msg:
        print("ALERT:", msg)


if __name__ == "__main__":
    main()
