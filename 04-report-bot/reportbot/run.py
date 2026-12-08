"""Morning job: read yesterday's numbers, build message and chart, send or print."""
import argparse
import csv
import urllib.error
from pathlib import Path

from .metrics import kpis
from .report import chart, message
from .telegram import credentials, send_photo


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="data/daily.csv")
    p.add_argument("--date", help="report day, default the last day in the data")
    p.add_argument("--out", default="output")
    p.add_argument("--send", action="store_true", help="send to Telegram (needs TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID)")
    p.add_argument("--only-if-alert", action="store_true", help="stay silent on a normal day")
    a = p.parse_args()
    with open(a.data, newline="") as f:
        table = kpis(list(csv.DictReader(f)))
    day = a.date or max(d for d, _ in table)
    text, found = message(table, day)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    chart(table, day, found, out / "chart.png")
    (out / "message.txt").write_text(text)
    print(text)
    if a.only_if_alert and not found:
        print("\nnormal day: nothing sent")
        return
    if a.send:
        token, chat = credentials()
        if not token or not chat:
            raise SystemExit("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be set to send")
        try:
            res = send_photo(token, chat, out / "chart.png", text)
        except urllib.error.HTTPError as e:
            raise SystemExit(f"Telegram refused the message: {e.code} {e.read().decode(errors='replace')}")
        print("\nsent" if res.get("ok") else f"\nTelegram refused: {res}")
    else:
        print(f"\ndry run: wrote {out / 'message.txt'} and {out / 'chart.png'}")


if __name__ == "__main__":
    main()
