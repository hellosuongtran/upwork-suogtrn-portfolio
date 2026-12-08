# Holdout: first and only blind run, before any change to the router

Saved output of that run. The router version it scored was not committed separately.

Today = 2026-11-27 (data through 2026-11-26).

### holdout: 26 of 30 handled as expected

| Expected | Questions | Handled as expected |
|---|---:|---:|
| answer with a query | 20 | 17 |
| ask back | 4 | 3 |
| decline | 6 | 6 |

Misses: 4, of which 2 gave a wrong answer and 2 asked back or declined where an answer was possible.

Numbers re-computed in plain Python: 19 of 19 queries agree.

| Question | Expected | Got | Kind of miss |
|---|---|---|---|
| how many orders did we get yesterday in district one | `metric_total {'metric': 'orders', 'start': '2026-11-26', 'end': '2026-11-26', 'district': 'District 1'}` | `metric_total {'metric': 'orders', 'start': '2026-11-26', 'end': '2026-11-26'}` | wrong answer |
| tỉ lệ hủy đơn tuần này | `clarify` | `metric_total {'metric': 'cancelled', 'start': '2026-11-23', 'end': '2026-11-26'}` | wrong answer |
| orders last week compared with the week before | `compare_periods {'metric': 'orders', 'start_a': '2026-11-16', 'end_a': '2026-11-22', 'start_b': '2026-11-09', 'end_b': '2026-11-15'}` | `clarify` | safe |
| average delivery time yesterday vs the day before | `compare_periods {'metric': 'avg_delivery_min', 'start_a': '2026-11-26', 'end_a': '2026-11-26', 'start_b': '2026-11-25', 'end_b': '2026-11-25'}` | `clarify` | safe |
