"""Score the gate against the injected defects in labels.csv."""
import argparse
import csv
from collections import Counter

VERDICTS = ("pass", "fix", "block", "pending")


def load(path, key="order_id"):
    with open(path, newline="") as f:
        return {r[key]: r for r in csv.DictReader(f)}


def score(labels, verdicts):
    pairs = [(labels[k]["expected"], verdicts[k]["verdict"], labels[k]["defect"], verdicts[k]["decided_by"]) for k in labels]
    n = len(pairs)
    matrix = Counter((e, p) for e, p, _, _ in pairs)
    defective = [x for x in pairs if x[0] != "pass"]
    caught = sum(p in ("fix", "block") for _, p, _, _ in defective)
    clean = [x for x in pairs if x[0] == "pass"]
    false_stop = sum(p in ("fix", "block") for _, p, _, _ in clean)
    exact = sum(e == p for e, p, _, _ in pairs)
    ai = [x for x in pairs if x[3] == "ai_review"]
    ai_ok = sum(e == p for e, p, _, _ in ai)
    per_defect = Counter()
    per_defect_ok = Counter()
    for e, p, d, _ in pairs:
        per_defect[d] += 1
        per_defect_ok[d] += e == p
    lines = [
        "# Gate score against injected defects",
        "",
        f"Orders: {n}. Orders with a defect that should be stopped: {len(defective)}.",
        "",
        "| Measure | Value |",
        "|---|---:|",
        f"| Defective orders stopped (fix or block) | {caught} of {len(defective)} ({caught / max(len(defective), 1):.1%}) |",
        f"| Good orders wrongly stopped | {false_stop} of {len(clean)} ({false_stop / max(len(clean), 1):.2%}) |",
        f"| Exact verdict match, all orders | {exact} of {n} ({exact / n:.1%}) |",
        f"| Exact verdict match, AI-reviewed orders | {ai_ok} of {len(ai)} ({ai_ok / max(len(ai), 1):.1%}) |",
        "",
        "| Expected \\ Got | " + " | ".join(VERDICTS) + " |",
        "|---|" + "---:|" * len(VERDICTS),
    ]
    for e in ("pass", "fix", "block"):
        lines.append(f"| {e} | " + " | ".join(str(matrix[(e, p)]) for p in VERDICTS) + " |")
    lines += ["", "| Injected defect | Orders | Correct verdict |", "|---|---:|---:|"]
    for d, c in sorted(per_defect.items(), key=lambda x: -x[1]):
        lines.append(f"| {d} | {c} | {per_defect_ok[d]} ({per_defect_ok[d] / c:.0%}) |")
    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--labels", default="data/labels.csv")
    p.add_argument("--verdicts", default="output/verdicts.csv")
    p.add_argument("--out", default="output/score.md")
    a = p.parse_args()
    text = score(load(a.labels), load(a.verdicts))
    with open(a.out, "w") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    main()
