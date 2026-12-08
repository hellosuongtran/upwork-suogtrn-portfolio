# 05 · Internal ops assistant

![Ask the data in chat, get a number you can trace](cover.svg)

## In plain words

**Who it is for:** dispatchers, team leads and support staff at a delivery company.
**Before:** "how many failed deliveries in District 7 yesterday?" goes to the one analyst, in chat,
many times a day. The answer comes back hours later, or from a dashboard nobody filters the same way.
**After:** they ask the assistant in English or Vietnamese and get the number in under a second,
with the date range, how many orders it is based on, and the exact query behind it. When it
cannot place a word, a district or a period, it asks back. It will not give out phone numbers or
addresses, and it does not guess causes or forecast.
**What you get:** the assistant on your data, a short list of approved queries your team signs
off on, and a question set to test it before anyone relies on it.

<img src="results/chat_preview.png" alt="A chat with the assistant" width="460">

*A chat with the assistant. Every reply in the image is real output on synthetic data.*

## How it works

**Client (fictional):** Swiftdrop, a last-mile delivery operator.
**My role:** metric definitions, approved queries, question router, safety rules, evaluation, tests.
**Stack:** Python, SQLite (stands in for the warehouse), Claude tool use as an optional brain.

```mermaid
flowchart LR
    Q[Question in chat] --> B{Brain}
    B -->|offline rules| R[Pick one approved query<br/>and its arguments]
    B -->|Claude, optional| R
    B -->|unclear| A1[Ask back]
    B -->|private, forecast, why| A2[Decline and say why]
    R --> V[Check the arguments again]
    V --> D[(Warehouse<br/>read-only)]
    D --> F[Answer: number, base,<br/>period, query]
```

The assistant can run only four queries: a total, a split (by district, day or driver), a
comparison of two periods, and the status of one order. It works with eleven metrics: orders,
delivered, failed, cancelled, late, failed rate, on-time rate, late rate, average delivery time,
COD collected and active drivers. "On time" means delivered within 60 minutes.

## Design decisions

1. **No free SQL, from people or from a model.** The brain only picks a query from the catalog
   and fills in its arguments. Each argument is checked against a fixed list (metric, district,
   grouping, date format) and bound as a parameter, and the database is opened read-only. A
   metric name like `orders; DROP TABLE orders` is refused before any SQL is built.
2. **Private data is out of reach, not just "not asked for".** The tables hold phone numbers,
   but no approved query selects them, and a test checks that. Questions that ask for contact
   details in so many words are also declined up front.
3. **Ask back on anything it cannot place.** The offline brain has a fixed vocabulary. A word
   it does not know ("Distrct", "weekend"), a number it cannot place ("between 1 and 7 nov"), a
   negation ("not delivered", "except District 7"), a place word without a place, one named
   driver, or a rate it does not define ("cancellation rate") gets one short question back. It
   never answers for the whole city because it could not read the district.
4. **Every number carries its context.** The period actually used, how many orders a rate is
   based on (in comparisons too), and the query with its arguments. When the period asked for
   goes past the data, the reply says which part was covered.
5. **Fair comparisons.** "This week vs last week" on a Friday compares 4 days with 7, so counts
   are compared per day, and active drivers are reported as not comparable. "The week before"
   means the same weekdays one week earlier; "the week before last" is the full calendar week.
   A comparison is one line, so a comparison that also asks for a split or a ranking asks back.
   "How many delivered on time" asks back too: on time exists as a rate, not as a count.
6. **No ranking on numbers that cannot rank.** A driver needs at least 20 orders behind a rate
   before being ranked by it. Cancelled orders have no driver, so "cancellations by driver" is
   declined rather than shown as a list of zeros.
7. **Two brains, one catalog.** The offline brain is rule-based, in English and Vietnamese.
   The Claude brain (`--brain claude`) gets the same four queries as tools. What the catalog
   enforces holds for both: argument checks, the 20-order minimum, no driver split for
   cancellations, and the per-day figures and coverage flags in every result. The query line
   under a Claude reply is written by code from the queries that actually ran. Asking back on
   unclear wording and using those flags in the wording are instructions to Claude, not code.

## Results (synthetic data)

Sixty days of orders (88,378 orders, six districts, 150 drivers). Two question sets, each listing
what a careful analyst would do with every question: answer with a specific query, ask back, or
decline. The dev set was used while building the router. The holdout set was written before
the router first ran and was scored once, blind. Full tables in [results/score.md](results/score.md)
and [results/holdout_at_freeze.md](results/holdout_at_freeze.md).

| Measure | Value |
|---|---:|
| Dev set, handled as expected | 40 of 40 |
| Holdout, first blind run | 26 of 30 |
| of the 4 misses: wrong answer | 2 ("district one" answered for the whole city; "cancellation rate" answered as a count) |
| of the 4 misses: asked back where it could have answered | 2 ("the week before", "the day before") |
| Holdout now, after fixes | 30 of 30, no longer a blind test |
| SQL values that match a separate plain-Python computation | 48 of 48 |
| Time per question | about 13 ms |

After the blind run, a review fed the bot 98 harder questions: typos, negations, odd dates,
single drivers, rankings and comparisons (`questions/probes.txt`). It answered some with the
wrong number or the wrong order, so the vocabulary check and rules in point 3 to 6 were added.
On those 98 it now answers 54, asks back on 36 and declines 8; this set has no expected answers
and is not scored.

What these results do and do not show:

- The question sets and the router were written by the same person, so the scores show that the
  router does what it was designed to do. They do not measure how it handles the wording of real
  staff. On a client project the first step is to collect a few weeks of the questions people
  really ask and score against those.
- The plain-Python check re-computes the value for the query the router chose. It does not check
  that the router chose the right query, nor the order or cut-off of a ranking.
- Wording made only of words it knows can still be misread.
- The Claude brain is built and its tool loop has a mocked test, but this demo does not report a
  score for it.

## Run it

```bash
pip install -r requirements.txt
python -m pytest -q
python -m opsbot.generate                      # 60 days of synthetic orders in data/ops.db
python -m opsbot.ask "failed rate in District 7 last week"
python -m opsbot.ask                           # interactive
python -m opsbot.evaluate                      # scores both question sets
```

To let Claude read the questions instead of the rules: `pip install -r requirements-claude.txt`,
sign in with `ant auth login` (or set `ANTHROPIC_API_KEY`), then add `--brain claude`.

## Files

| Path | What it does |
|---|---|
| `opsbot/catalog.py` | the four approved queries, metric definitions, argument checks, tool schemas |
| `opsbot/router.py` | offline brain: question to query, question back, or refusal |
| `opsbot/answer.py` | the reply, in the asker's language, with its query |
| `opsbot/claude_agent.py` | Claude brain: same catalog, called as tools |
| `opsbot/ask.py` | command line and interactive chat |
| `opsbot/evaluate.py` | scores the question sets, re-computes every number in plain Python |
| `opsbot/generate.py` | synthetic warehouse, phone numbers included on purpose |
| `questions/` | dev and holdout sets with the expected handling; `probes.txt`, the review's unscored stress questions |
