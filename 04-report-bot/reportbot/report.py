"""Build the morning message and its chart for one day."""
import html
import math
from datetime import date, timedelta

from .metrics import LABEL, alerts

CAPTION_LIMIT = 1024  # Telegram's limit for a photo caption
MAX_ALERT_LINES = 6
FMT = {"orders": "{:,.0f}", "failed_rate": "{:.1%}", "on_time_rate": "{:.1%}", "avg_delivery_min": "{:.0f} min"}


def fmt(metric, v):
    return FMT[metric].format(v)


def message(table, day):
    today = table[(day, "ALL")]
    prev = (date.fromisoformat(day) - timedelta(days=7)).isoformat()
    week = table.get((prev, "ALL"))
    found = alerts(table, day)
    d = date.fromisoformat(day)
    lines = [f"<b>Daily ops report · {d:%a %d %b %Y}</b>", ""]
    for m in ("orders", "on_time_rate", "failed_rate", "avg_delivery_min"):
        delta = ""
        if week:
            if m == "orders":
                delta = f" ({(today[m] / week[m] - 1):+.0%} vs last {d:%a})"
            elif m == "avg_delivery_min":
                delta = f" ({round(today[m] - week[m]) or 0:+d} min vs last {d:%a})"
            else:
                delta = f" ({(today[m] - week[m]) * 100:+.1f} pts vs last {d:%a})"
        lines.append(f"{LABEL[m]}: {fmt(m, today[m])}{delta}")
    lines.append("")
    if found:
        lines.append(f"⚠️ <b>{len(found)} number{'s' if len(found) > 1 else ''} out of the usual range</b>")
        for a in found[:MAX_ALERT_LINES]:
            where = "City" if a["scope"] == "ALL" else html.escape(a["scope"])
            lines.append(f"• {where}: {LABEL[a['metric']].lower()} {fmt(a['metric'], a['value'])}, usually {fmt(a['metric'], a['expected'])}")
        if len(found) > MAX_ALERT_LINES:
            lines.append(f"… and {len(found) - MAX_ALERT_LINES} more, full list in the run log")
    else:
        lines.append("✅ Everything within the usual range.")
    text = "\n".join(lines)
    while len(text) > CAPTION_LIMIT and len(lines) > 8:
        lines.pop(-2)
        text = "\n".join(lines)
    return text, found


def chart(table, day, found, path, days=30):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    end = date.fromisoformat(day)
    dates = [(end - timedelta(days=i)).isoformat() for i in range(days - 1, -1, -1)]
    focus = [a for a in found if a["scope"] != "ALL"][:1] or found[:1]
    navy, sky, pink, grey = "#0a2540", "#8fd3ff", "#ff5c8a", "#9aa8b6"
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8, 6), dpi=150, sharex=True)
    xs = range(len(dates))
    def val(d, scope, metric, scale=1):
        v = table.get((d, scope))
        return v[metric] * scale if v else math.nan

    orders = [0 if math.isnan(val(d, "ALL", "orders")) else val(d, "ALL", "orders") for d in dates]
    ax1.bar(xs, orders, color=[navy if d == day else sky for d in dates], width=0.75)
    ax1.set_title("Orders per day, city", loc="left", fontsize=11, color=navy)
    if focus:
        a = focus[0]
        scale = 100 if a["metric"].endswith("rate") else 1
        series = [val(d, a["scope"], a["metric"], scale) for d in dates]
        ax2.plot(xs, series, color=navy, lw=2)
        ax2.scatter([len(dates) - 1], [series[-1]], color=pink, s=60, zorder=3)
        ax2.axhline(a["expected"] * scale, color=grey, ls="--", lw=1)
        unit = " (%)" if scale == 100 else ""
        ax2.set_title(f"{LABEL[a['metric']]}{unit}, {a['scope'] if a['scope'] != 'ALL' else 'city'}: dashed line is the usual level", loc="left", fontsize=11, color=navy)
    else:
        on_time = [val(d, "ALL", "on_time_rate", 100) for d in dates]
        ax2.plot(xs, on_time, color=navy, lw=2)
        ax2.set_title("On time (%), city", loc="left", fontsize=11, color=navy)
    ax2.set_xticks(list(xs)[::5])
    ax2.set_xticklabels([date.fromisoformat(d).strftime("%d/%m") for d in dates][::5])
    for ax in (ax1, ax2):
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.tick_params(colors=navy, labelsize=9)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
