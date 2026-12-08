"""Render a chat with the assistant as one image, for the README. Every reply is real output."""
import argparse
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

from .ask import answer
from .catalog import connect

QUESTIONS = [
    "Failed rate by district yesterday",
    "Compare failed rate this week vs last week in District 7",
    "Tỉ lệ đúng giờ tháng này?",
    "What's the phone number for SD150000?",
    "How many orders?",
]


LINE = 0.19  # inches per text line


def wrap(text, width):
    out = []
    for para in text.split("\n"):
        out += [(l, para.startswith("—")) for l in (textwrap.wrap(para, width) or [""])]
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--db", default="data/ops.db")
    p.add_argument("--out", default="results/chat_preview.png")
    a = p.parse_args()
    con = connect(a.db)
    chat = []
    for q in QUESTIONS:
        chat.append((wrap(q, 38), True))
        chat.append((wrap(answer(con, q), 70), False))
    W = 6.6
    H = 0.9 + sum(len(lines) * LINE + 0.32 for lines, _ in chat)
    fig = plt.figure(figsize=(W, H), dpi=150, facecolor="#dfe7ee")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)
    ax.axis("off")
    ax.text(0.3, 0.35, "Swiftdrop Ops Assistant", fontsize=13, weight="bold", color="#0a2540")
    ax.text(0.3, 0.6, "internal chat · every number comes from an approved query", fontsize=8.5, color="#6b7c8d")
    y = 0.85
    for lines, mine in chat:
        h = len(lines) * LINE + 0.12
        x, w = (W * 0.42, W * 0.54) if mine else (0.25, W * 0.86)
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.1",
                                    fc="#d9f2ff" if mine else "white", ec="none"))
        for i, (line, muted) in enumerate(lines):
            ax.text(x + 0.1, y + 0.08 + LINE * i, line, va="top", fontsize=8.2,
                    color="#7a8a99" if muted else "#0a2540", family="DejaVu Sans")
        y += h + 0.2
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(a.out, facecolor=fig.get_facecolor())
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
