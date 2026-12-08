# 04 · Daily report bot on Telegram

![Yesterday's numbers at 07:00, and a flag only when one moves](cover.svg)

## In plain words

**Who it is for:** the operations manager and team leads at a delivery company.
**Before:** every morning someone exports yesterday's numbers, builds a chart in a spreadsheet,
screenshots it into the team chat, and nobody can tell at a glance whether a number is bad.
**After:** at 07:00 a message lands in the team's Telegram group: four numbers, a chart, and a
red line only when something is out of its usual range, saying where and by how much. On a
normal day it reads at a glance.
**What you get:** the bot, the schedule, and alert rules that need two signals before they
flag anything, tuned on your own history before go-live.
**Typical timeline:** the first message in your group within about 1 week.

## How it works

**Scenario:** a last-mile delivery operator.
**My role:** metric definitions, alert rules, chart and message design, scheduling, tests.
**Stack:** Python, matplotlib, Telegram Bot API (standard library HTTP), GitHub Actions.

```mermaid
flowchart LR
    A[(Daily numbers<br/>per district)] --> B[KPIs<br/>city + each district]
    B --> C{Out of the<br/>usual range?}
    C -->|yes| D[Message with<br/>flag + focus chart]
    C -->|no| E[Short all-clear<br/>or stay silent]
    D --> T[Telegram group]
    E --> T
    S[Schedule 07:00] --> A
```

| Metric | "Usual" means | Flagged when |
|---|---|---|
| Orders | same weekday, last 4 weeks | off by an amount the team would act on, and far outside the usual spread |
| Failed deliveries | last 28 days | higher by an amount the team would act on, and far outside the usual spread |
| On time | last 28 days | lower by an amount the team would act on, and far outside the usual spread |
| Average delivery time | last 28 days | longer by an amount the team would act on, and far outside the usual spread |

## Design decisions (technical)

1. **Two tests before a flag.** A number must be far outside its usual spread (a robust
   z-score, from median and median absolute deviation) *and* move by an amount someone
   would act on. Either test alone floods the chat.
2. **Orders compare with the same weekday.** Sunday is always quieter than Monday; comparing
   with yesterday would flag every Sunday.
3. **A floor on the spread.** Four calm weeks can make the spread tiny, so a normal wobble
   looks extreme. The spread never drops below a set minimum per metric.
4. **Better is not an alert, except for orders.** Fewer failures, a higher on-time rate or
   faster deliveries are reported in the numbers, not flagged. Orders are flagged both ways:
   a sudden jump can be a promotion nobody announced or orders counted twice.
5. **The chart follows the flag.** On an alert day the second chart shows the metric and
   district that moved, against its usual level. On a normal day it shows on-time rate.
6. **Quiet mode.** `--only-if-alert` sends nothing on a normal day, for groups that want
   messages only when something is wrong.
7. **Fits in one message.** Telegram caps a photo caption at 1,024 characters. The message
   lists at most six flags and says how many more there are; names are escaped so a district
   called "Q1 & Q3" cannot break it. If Telegram refuses, the job fails loudly instead of
   pretending it sent.

## How it is tested

A generator creates synthetic daily numbers with known incidents injected. A backtest runs the
alert rules on every day and checks that each incident is flagged and that quiet days stay
quiet. Unit tests cover the metrics, the message, the size limit and the Telegram call. On a
client project the thresholds are tuned on a few months of the client's own history first.

## Run it

```bash
pip install -r requirements.txt
python -m pytest -q
python -m reportbot.generate                 # 90 days of synthetic numbers
python -m reportbot.run                      # dry run: output/message.txt and output/chart.png
python -m reportbot.backtest                 # alerts on every day against the incidents
TELEGRAM_BOT_TOKEN=... TELEGRAM_CHAT_ID=... python -m reportbot.run --send
```

`.github/workflows/report-bot-daily.yml` runs the send from GitHub Actions. It starts by hand;
uncomment the `schedule` line for 07:00 Vietnam time, and add the two values as repository
secrets.

## Files

| Path | What it does |
|---|---|
| `reportbot/metrics.py` | KPIs per day and scope, usual range, the two-test flag |
| `reportbot/report.py` | message text and chart |
| `reportbot/telegram.py` | sends the chart and caption with the Bot API |
| `reportbot/run.py` | the morning job: dry run, send, or stay quiet |
| `reportbot/backtest.py` | runs the flag on every day and scores it |
| `reportbot/generate.py` | synthetic numbers with injected incidents |
