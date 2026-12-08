"""Ask the ops assistant from the command line.

    python -m opsbot.ask "failed rate in District 7 last week"
    python -m opsbot.ask                    # interactive
    python -m opsbot.ask --brain claude "…" # Claude picks the query (needs a Claude API sign-in)
"""
import argparse
from datetime import date, timedelta

from .answer import reply
from .catalog import connect, data_range
from .router import route


def today_for(con):
    """The data is loaded through yesterday, so "today" is the day after the last loaded day."""
    return data_range(con)[1] + timedelta(days=1)


def answer(con, question, brain="offline", today=None):
    today = today or today_for(con)
    if brain == "claude":
        from .claude_agent import ClaudeAgent

        return ClaudeAgent(con).ask(question, today)
    return reply(con, route(question, today))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("question", nargs="*")
    p.add_argument("--db", default="data/ops.db")
    p.add_argument("--brain", choices=["offline", "claude"], default="offline")
    p.add_argument("--today", help="YYYY-MM-DD; defaults to the day after the last loaded day")
    a = p.parse_args()
    con = connect(a.db)
    today = date.fromisoformat(a.today) if a.today else None
    if a.question:
        print(answer(con, " ".join(a.question), a.brain, today))
        return
    while True:
        try:
            q = input("> ").strip()
        except EOFError:
            break
        if q:
            print(answer(con, q, a.brain, today), "\n")


if __name__ == "__main__":
    main()
