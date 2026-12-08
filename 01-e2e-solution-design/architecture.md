# Architecture · delivery operations scenario

## Components

| Layer | Component | Choice | Why |
|---|---|---|---|
| Ingestion | Daily and hourly loads | Airflow (heavy), n8n (light, team-editable) | Retries and backfills for big jobs; ops can edit simple flows |
| Storage | Warehouse | BigQuery, date-partitioned tables | Pay per query, scales with orders |
| Quality | Quality gate | SQL rules + LLM review of uncertain rows | Cheap and auditable for clear cases, judgment only where needed |
| Services | Claim reconciliation | Python job + Google Sheets write-back | Finance keeps working in Sheets |
| Services | Report bot | Scheduled job + Telegram Bot API | The team already lives in Telegram |
| Services | Ops agent | Claude API with tool calls to approved queries | Answers from live data with a fixed, safe set of queries |
| Ops | Monitoring | Freshness and volume checks, alert to Telegram | Silent when normal |
| Delivery | CI | GitHub Actions: lint, tests, deploy | Every change reviewed and repeatable |

## Data flow

```mermaid
sequenceDiagram
    participant S as Order system
    participant I as Ingestion
    participant W as Warehouse
    participant Q as Quality gate
    participant L as LLM reviewer
    participant T as Telegram
    S->>I: new orders (hourly)
    I->>W: load partition
    W->>Q: run rules on new rows
    Q->>L: uncertain rows only
    L-->>Q: verdict + reason
    Q->>W: write pass / fix / block
    Q-->>T: alert if block rate jumps
```

## Failure handling

| Failure | Detection | Response |
|---|---|---|
| Source late or empty | Freshness check per table | Alert owner, report bot waits and says why |
| LLM unavailable or slow | Timeout per call | Uncertain rows stay "pending", rules still run |
| Rule change breaks output | Tests on a fixed sample in CI | Deploy blocked |
| Bad claim verdict | Human approval above threshold, audit log | Reversible before payment |

## Security and access

- Service accounts with read-only access to sources; write only to the platform's own tables.
- Personal fields masked before anything reaches the LLM or the chat.
- The agent can only run a reviewed list of queries; it cannot write SQL freely.

## Cost drivers

- Warehouse: bytes scanned. Every table is partitioned by date and every query filters it.
- LLM: number of uncertain rows. Rules are tuned so only a small share reaches the model.
- Everything else runs on small scheduled jobs.
