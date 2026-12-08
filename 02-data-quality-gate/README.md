# 02 · Data quality gate with AI review

![Bad orders stopped before they reach a driver](cover.svg)

## In plain words

**Who it is for:** any team that receives orders, forms or records from outside and pays for
the bad ones later (a failed delivery, a wrong invoice, a call to the customer).
**Before:** wrong pins, unclear addresses and duplicates reach drivers; someone finds out when
the trip has already failed.
**After:** every new order is checked before dispatch. Clear problems are stopped by fixed
rules; the unclear ones are read by an AI reviewer the way a dispatcher would read them, and
each order leaves with one verdict and a reason anyone can understand.
**What you get:** the checks, the AI review step, a daily summary, an alert when too much is
blocked, and a test set that measures the gate on every change.
**Typical timeline:** a first version on your data in about 2 weeks.

**Scenario:** a last-mile delivery operator in Ho Chi Minh City.
**My role:** rule design, AI reviewer, evaluation harness, CI.
**Stack:** Python, Claude API (structured output), GitHub Actions.

## The problem

Orders reach drivers with missing pins, pins in the wrong district, addresses like
"same place as last time", duplicates and impossible weights. Each one costs a failed trip, a
call to the sender and a late delivery. Checking every order by hand does not scale, and a
fixed rulebook alone either lets the odd cases through or stops too many good orders.

## The solution

A gate runs on every new batch of orders. Clear cases are settled by rules, which cost
nothing and never change their mind. Only the orders the rules cannot settle go to an AI
reviewer, which reads the address the way a dispatcher would and returns a verdict with a
short reason. Every order leaves with exactly one verdict: **pass**, **fix** (back to the
sender) or **block**.

```mermaid
flowchart LR
    A[New orders] --> B[Rules<br/>coords, pin distance, address,<br/>COD, weight, duplicates]
    B -->|block or fix| D[Verdicts]
    B -->|clean| D
    B -->|uncertain| C[AI reviewer<br/>batches of 25,<br/>JSON schema output]
    C --> D
    C -.->|API down| P[Held for a person]
    D --> E[verdicts.csv<br/>summary.md]
    D --> F{Block rate<br/>above 5%?}
    F -->|yes| G[Alert]
```

## Design decisions (technical)

1. **Rules first, AI second.** Rules settle most orders; only the ones they cannot settle go to
   the AI reviewer, so cost and latency scale with the hard cases, not with volume.
2. **Three verdicts, not a score.** Operations acts on "dispatch, send back, reject". A
   probability would need a person to turn it into one of those anyway.
3. **Structured output.** The reviewer must answer in a fixed JSON schema (order id, verdict,
   reason), so a malformed reply cannot reach the verdict file.
4. **Fail closed.** If the API is down, refuses, or returns a reply that does not parse, the
   orders in that batch are marked `pending` and held for a person. Nothing passes because
   the reviewer was unavailable.
5. **Measured, not claimed.** The data generator injects known kinds of defects and writes
   the verdict a careful dispatcher would reach. The evaluator scores every run against it.
6. **Runs without the API.** An offline reviewer with fixed heuristics lets anyone run the
   whole pipeline, and CI runs it on every push that touches this case.

## How it is tested

A generator creates synthetic orders with known, labelled defects and the verdict a careful
dispatcher would reach. An evaluator scores every run against those labels, per defect type,
so a change that lets more bad orders through shows up before it ships. CI runs the tests and
the evaluation on every change to this case.

## Run it

```bash
pip install -r requirements.txt
python -m pytest -q
python -m quality_gate.generate --n 2000 --seed 42
python -m quality_gate.gate --reviewer offline          # or --reviewer claude
python -m quality_gate.evaluate
```

`--reviewer claude` needs Claude API access (`ant auth login`, or `ANTHROPIC_API_KEY`).

## Files

| Path | What it does |
|---|---|
| `quality_gate/generate.py` | synthetic orders with injected defects and expected verdicts |
| `quality_gate/rules.py` | deterministic checks and duplicate detection |
| `quality_gate/reviewer.py` | Claude reviewer and offline heuristic reviewer |
| `quality_gate/gate.py` | runs the gate, writes verdicts, summary and alert |
| `quality_gate/evaluate.py` | scores a run against the injected labels |
| `tests/` | unit tests for every rule |
