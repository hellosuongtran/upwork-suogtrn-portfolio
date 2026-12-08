# 01 · End-to-end solution design: automating a delivery ops team

![From six manual tools to one automated ops system](cover.svg)

## In plain words

**Who it is for:** a business owner or ops lead whose team runs on spreadsheets, chat groups
and copy-paste, and who knows "we should automate this" but not where to start.
**Before:** six tools, daily manual exports, errors found by the customer, and a request for
"a chatbot" that would have answered from messy data.
**After:** one map of how work flows today, a ranked list of what to automate first and why,
an architecture that fits together, and a week-by-week plan with costs.
**What you get:** a discovery report, an architecture, and a roadmap you can build with me or
with anyone else.
**Typical timeline:** about 1 week, fixed price.

**Scenario:** a last-mile delivery operator.
**My role:** discovery, solution design, architecture, roadmap and cost estimate.
**Deliverables:** [discovery report](discovery.md) · [architecture](architecture.md) · roadmap and cost (below).

## The problem

The operations team runs the business from spreadsheets, chat groups and exports. Every
morning someone pulls yesterday's numbers by hand. Bad addresses and wrong pins reach drivers
because nobody checks incoming orders. Partner claims arrive as monthly files and are settled
line by line. Drivers and support staff ask the same data questions in chat all day.

The team asked for "a chatbot". Discovery showed the chatbot was the last piece, not the first:
it can only answer well once the data underneath is clean and in one place.

## The solution at a glance

```mermaid
flowchart LR
    subgraph Sources
        A[Order system]
        B[Driver app GPS]
        C[Partner claim files]
        D[Support chat]
    end
    subgraph Platform
        E[Scheduled ingestion<br/>Airflow / n8n]
        F[(Warehouse<br/>BigQuery)]
        G[Quality gate<br/>rules + LLM review]
    end
    subgraph Services
        H[Claim reconciliation]
        I[Daily report bot<br/>Telegram]
        J[Ops AI agent]
    end
    K[Monitoring and alerts]
    A --> E
    B --> E
    C --> E
    E --> F --> G
    G --> H
    G --> I
    G --> J
    D --> J
    E -.-> K
    G -.-> K
    H -.-> K
```

Each service is its own case study: the [quality gate](../02-data-quality-gate/) (02),
[claim reconciliation](../03-claim-reconciliation/) (03), the [report bot](../04-report-bot/)
(04) and the [AI agent](../05-ops-assistant/) (05).

## Key design decisions (technical)

- **Data first, bot last.** The quality gate and the warehouse are built before any user-facing
  piece, so every later service reads the same checked data.
- **Rules decide, the LLM reviews.** Deterministic rules settle clear cases; only uncertain cases
  go to an LLM, with its reasoning logged. Cost stays predictable and every verdict can be audited.
- **Alert on change, stay quiet otherwise.** Reports and monitors message the team only when a
  number moves past a threshold, so alerts keep being read.
- **Human in the loop where money moves.** Claim verdicts above a set amount wait for a person's
  approval before they are paid.
- **Low-code where the team will maintain it, code where it must scale.** n8n for flows the ops
  team edits; Python and Airflow for heavy daily jobs.

## Roadmap and cost

| Phase | Scope | Duration | Estimate |
|---|---|---|---|
| 0. Discovery | Process map, opportunity ranking, this design | 1 week | fixed price |
| 1. Foundation | Ingestion, warehouse, quality gate | 3 weeks | 3 milestones |
| 2. Quick wins | Daily report bot, claim reconciliation | 2 weeks | 2 milestones |
| 3. AI agent | Ops chatbot on checked data | 2 weeks | 1 milestone |
| 4. Run | Monitoring, fixes, new flows | ongoing | monthly |

The order follows the [opportunity ranking](discovery.md#opportunity-ranking): quick wins come
right after the foundation so the team sees value within a month.

## Expected outcome

For this scenario the design targets the manual hours listed in the
[discovery report](discovery.md#current-process): the morning report, order checks and claim
settlement move from people to scheduled jobs, and staff questions move from chat to the agent.
Each component is built and tested in cases 02 to 05.

## Tools

Airflow · n8n · BigQuery · Python · Claude API · Telegram Bot API · Google Sheets
