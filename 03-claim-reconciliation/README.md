# 03 · Automated claim reconciliation

![A month of partner claims, settled line by line in seconds](cover.svg)

## In plain words

**Who it is for:** finance and ops teams that settle claims, refunds or invoices against their
own records every month.
**Before:** someone opens each line of the partner's file, looks the order up in three places,
applies the policy from memory and types an amount. It takes days and two people disagree.
**After:** the file goes in as the partner sent it; every line comes back with approve,
partial or reject, the amount, and the reason, in the sheet the team already uses. Lines the
system cannot read for certain are left for a person, never guessed.
**What you get:** the policy written as clear rules, the matching engine, the write-back to
Google Sheets, and tests for every rule.

![Partner claims, reconciled](results/sheet_preview.png)

**Client (fictional):** Swiftdrop, a last-mile delivery operator.
**My role:** policy design, parser for messy partner files, reconciliation engine, Google Sheets write-back, tests.
**Stack:** Python (standard library), Google Sheets API, GitHub Actions. Runs on synthetic data.

## The problem

Every month each merchant partner sends a file of claims: COD not remitted, parcels lost or
damaged, late deliveries, wrong fees. Someone on the ops team opens each line, looks the order
up in three places, applies the policy from memory and types an amount. It takes days, two
people reach different amounts for the same case, and the partner gets no reason they can check.

## The solution

The claim policy is written down as code, one function per claim type. The engine reads the
partner's file as it arrives, matches each claim to the order and the COD remittance ledger,
and returns a verdict, an amount and a one-line reason for every claim. Anything it cannot read
goes to a person instead of being guessed.

```mermaid
flowchart LR
    A[Partner claim file<br/>mixed formats] --> B[Parser<br/>order id, type, amount, date]
    O[(Orders)] --> C
    R[(COD remittance ledger)] --> C
    B --> C[Policy engine<br/>window, duplicates,<br/>one rule per claim type]
    B -->|cannot read| H[Held for a person]
    C --> D[reconciled.csv<br/>report.md]
    D --> S[Google Sheet<br/>team's reconciliation tab]
```

| Claim type | What the engine checks | Amount owed |
|---|---|---|
| COD not remitted | delivered, COD collected, sum in the remittance ledger | COD minus what was remitted |
| Lost | order status, proof of delivery | declared value, capped at 3,000,000 VND |
| Damaged | driver's damage report at delivery, days between delivery and claim | full value with a report; half within 2 days without one |
| Late | delivery time against the SLA of the service | the delivery fee |
| Overcharge | billed fee against the tariff (distance, weight) | the difference |
| All types | order exists, filed within 30 days, not a duplicate | – |

The amount paid is never more than the partner claimed. A second claim on the same order and
claim type is rejected as a duplicate of the first one filed; a corrected amount is handled
by amending the first claim. Owed equal to claimed is
**approve**, less is **partial**, nothing is **reject**.

## Design decisions

1. **Policy as code, one function per type.** Ops can read each rule, and a policy change is
   one reviewed edit with a test, not a memo.
2. **A reason on every line.** "COD 1,992,000 collected and not remitted" lets the partner
   check the verdict without a call.
3. **Read what partners actually send.** Order ids as `SD202635`, ` sd201939 `, `SD-201262` or
   `Đơn SD202635`; amounts as `1.381.000`, `4,891,000 VND` or `17000`; dates as
   `05/12/2026`, `05-12-2026` or `2026-12-05`; claim types in Vietnamese with or without
   accents, or in English.
4. **Never guess.** A claim is held for a person, with the reason, when its order id, type,
   amount or date cannot be read with certainty: an amount like `1,5 triệu` or `500k`, an id
   with a digit too many or two ids on one line, a type that names two claims or a negation
   ("không mất hàng"), or a date before the order existed. None of these reaches a payout.
5. **The sheet is the interface.** The team already works in Google Sheets, so results go back
   there, to one tab, new rows first and leftovers cleared after, so a failed write never
   leaves the tab empty. The engine itself needs no Google account; the write-back is a
   separate step.

## Results (synthetic data)

One month: 3,000 orders, 400 claims across 18 scenarios. Full tables in
[results/report.md](results/report.md) and [results/score.md](results/score.md); a sample of the
[input](results/sample_partner_claims.csv) and the [output](results/sample_reconciled.csv).

| Measure | Value |
|---|---:|
| Claims settled automatically | 380 of 400 |
| Held for a person (type or amount unreadable) | 20 |
| Approve / partial / reject | 141 / 61 / 178 |
| Claimed | 587,150,000 VND |
| Approved | 219,377,500 VND |
| Run time for the month | under 0.1 s |

Every one of the 400 claims got the verdict and amount its scenario calls for. The generator
and the policy were written together, so this shows the engine applies the policy as written
on every scenario. It is not a measure of accuracy on a real partner's file; on real data the
first runs surface formats the parser has not seen, and those land in "held for a person".

## Run it

```bash
python -m pytest -q
python -m reconcile.generate          # synthetic orders, ledger, partner file, labels
python -m reconcile.run               # output/reconciled.csv and output/report.md
python -m reconcile.evaluate          # score against the scenario labels
python -m reconcile.sheets --dry-run  # what would be written to the sheet
```

To write to a real sheet: `pip install -r requirements-sheets.txt`, give a Google credential
access to the sheet (a service account, or `gcloud auth application-default login` with the
spreadsheets scope), then `python -m reconcile.sheets --spreadsheet-id <id> --tab reconciled`.

## Files

| Path | What it does |
|---|---|
| `reconcile/parse.py` | reads ids, claim types, amounts and dates as partners write them |
| `reconcile/policy.py` | tariff, SLA, caps and one rule per claim type |
| `reconcile/run.py` | matches claims to orders and the ledger, writes the outputs |
| `reconcile/sheets.py` | writes the result to a Google Sheet tab |
| `reconcile/generate.py` | synthetic month with 18 claim scenarios and expected outcomes |
| `reconcile/evaluate.py` | scores a run against the scenario labels |
