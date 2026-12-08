"""Render what the team sees in Telegram (chart plus caption) as one image, for the README."""
import argparse
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.image as mpimg
import matplotlib.pyplot as plt


def plain(text):
    text = re.sub(r"</?b>", "", text)
    return text.replace("⚠️", "⚠").replace("✅", "✓")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", default="output")
    p.add_argument("--out", default="results/telegram_preview.png")
    a = p.parse_args()
    run = Path(a.run)
    caption = plain((run / "message.txt").read_text()).split("\n")
    img = mpimg.imread(run / "chart.png")
    fig = plt.figure(figsize=(6, 9.2), dpi=150, facecolor="#dfe7ee")
    fig.text(0.06, 0.965, "Swiftdrop Ops Bot", fontsize=13, weight="bold", color="#0a2540")
    fig.text(0.06, 0.945, "bot · daily at 07:00", fontsize=9, color="#6b7c8d")
    card = fig.add_axes([0.04, 0.03, 0.92, 0.9])
    card.set_xlim(0, 1)
    card.set_ylim(0, 1)
    card.axis("off")
    card.add_patch(plt.Rectangle((0, 0), 1, 1, color="white", transform=card.transAxes, zorder=0))
    ax = fig.add_axes([0.06, 0.47, 0.88, 0.45])
    ax.imshow(img)
    ax.axis("off")
    y = 0.43
    for i, line in enumerate(caption):
        bold = i == 0 or line.startswith("⚠")
        color = "#c2185b" if line.startswith(("⚠", "•")) else "#0a2540"
        fig.text(0.07, y, line, fontsize=10.5, color=color, weight="bold" if bold else "normal", va="top")
        y -= 0.034 if line else 0.018
    fig.text(0.9, 0.045, "07:00 ✓✓", fontsize=8, color="#6b7c8d", ha="right")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(a.out, facecolor=fig.get_facecolor())
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
