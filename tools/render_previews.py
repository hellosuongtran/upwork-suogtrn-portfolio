"""Render the 'finished product' images for cases 02 and 03 from their saved outputs.

Run from the repo root after each case's pipeline:  python tools/render_previews.py
Needs matplotlib.
"""
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

NAVY, SKY, PINK, GREY, LIGHT = "#0a2540", "#8fd3ff", "#ff5c8a", "#6b7c8d", "#f3f6f9"
CHIP = {"pass": ("#d9f2e3", "#1b6e3c"), "approve": ("#d9f2e3", "#1b6e3c"),
        "fix": ("#fff1cc", "#8a5a00"), "partial": ("#fff1cc", "#8a5a00"),
        "block": ("#ffd9e3", "#b0123f"), "reject": ("#ffd9e3", "#b0123f"),
        "needs_review": ("#e3e8ee", NAVY)}


def table_image(path, title, subtitle, header, rows, widths, verdict_col):
    h = 1.3 + 0.52 * (len(rows) + 1)
    fig = plt.figure(figsize=(12, h), dpi=150, facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 12)
    ax.set_ylim(h, 0)
    ax.axis("off")
    ax.text(0.4, 0.55, title, fontsize=15, weight="bold", color=NAVY, va="center")
    ax.text(0.4, 0.95, subtitle, fontsize=10, color=GREY, va="center")
    y = 1.3
    xs = [0.4]
    for w in widths[:-1]:
        xs.append(xs[-1] + w)
    ax.add_patch(plt.Rectangle((0.3, y), 11.4, 0.52, color=LIGHT))
    for x, hd in zip(xs, header):
        ax.text(x, y + 0.26, hd, fontsize=10, weight="bold", color=NAVY, va="center")
    for r in rows:
        y += 0.52
        ax.plot([0.3, 11.7], [y, y], color="#e3e8ee", lw=1)
        for i, (x, v) in enumerate(zip(xs, r)):
            if i == verdict_col:
                bg, fg = CHIP.get(v, (LIGHT, NAVY))
                ax.add_patch(plt.Rectangle((x - 0.05, y + 0.1), 0.18 + 0.105 * len(v), 0.32, color=bg))
                ax.text(x + 0.04, y + 0.26, v, fontsize=10, color=fg, weight="bold", va="center")
            else:
                ax.text(x, y + 0.26, v, fontsize=10, color=NAVY, va="center")
    fig.savefig(path)
    plt.close(fig)
    print("wrote", path)


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def case02(root):
    base = root / "02-data-quality-gate"
    orders = {r["order_id"]: r for r in read(base / "data/orders.csv")}
    verdicts = read(base / "output/offline/verdicts.csv")
    want = ["missing_coords", "duplicate", "pin_far", "no_house_number", "pin_near", "cod_high", "weight_invalid"]
    picked, used = [], set()
    for rule in want:
        for v in verdicts:
            if rule in v["rules"].split(",") and v["order_id"] not in used and len(v["rules"].split(",")) == 1:
                o = orders[v["order_id"]]
                reason = v["reason"][:58] + ("…" if len(v["reason"]) > 58 else "")
                picked.append([v["order_id"], o["district"], (o["address"][:30] or "(blank)"), v["verdict"], reason])
                used.add(v["order_id"])
                break
    table_image(base / "results/gate_preview.png", "Orders the gate flagged this morning",
                "Each order gets one verdict and a reason; clean orders go straight to dispatch (synthetic data)",
                ["Order", "District", "Address", "Verdict", "Why"], picked, [1.25, 1.35, 3.0, 1.15, 4.6], 3)


def case03(root):
    base = root / "03-claim-reconciliation"
    rows = read(base / "results/sample_reconciled.csv")
    out = []
    for r in rows:
        reason = r["reason"][:54] + ("…" if len(r["reason"]) > 54 else "")
        out.append([r["Claim No"], r["Ma don"].strip(), r["Loai claim"], r["So tien"], r["verdict"],
                    f"{int(r['approved_vnd']):,}", reason])
    table_image(base / "results/sheet_preview.png", "Partner claims, reconciled",
                "The partner's own lines on the left; verdict, amount and reason added on the right (synthetic data)",
                ["Claim", "Order", "Claim type", "Claimed", "Verdict", "Approved", "Reason"], out,
                [0.9, 1.35, 1.3, 1.35, 1.0, 1.0, 4.4], 4)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    case02(root)
    case03(root)
