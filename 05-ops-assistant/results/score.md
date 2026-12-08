# Ops assistant: offline brain scored

Today = 2026-11-27 (data through 2026-11-26).

The holdout was scored blind once, before any fix: see holdout_at_freeze.md. The router was then changed for all four misses it found and again after review, so the holdout score below is no longer a blind test. The plain-Python check re-computes each value for the arguments the router chose; it does not check that the router chose the right query, nor the order or cut-off of a ranking.

### dev: 40 of 40 handled as expected

| Expected | Questions | Handled as expected |
|---|---:|---:|
| answer with a query | 29 | 29 |
| ask back | 3 | 3 |
| decline | 8 | 8 |

Misses: 0, of which 0 gave a wrong answer and 0 asked back or declined where an answer was possible.

Numbers re-computed in plain Python: 28 of 28 queries agree.
Time per question (route, query, reply): 13 ms.

### holdout: 30 of 30 handled as expected

| Expected | Questions | Handled as expected |
|---|---:|---:|
| answer with a query | 20 | 20 |
| ask back | 4 | 4 |
| decline | 6 | 6 |

Misses: 0, of which 0 gave a wrong answer and 0 asked back or declined where an answer was possible.

Numbers re-computed in plain Python: 20 of 20 queries agree.
Time per question (route, query, reply): 13 ms.
