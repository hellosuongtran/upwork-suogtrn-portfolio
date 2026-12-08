# Discovery report · Swiftdrop (fictional)

Two weeks of interviews with the ops lead, two dispatchers, one support agent and finance,
plus a review of their sheets and chat groups. All figures below are illustrative for this
fictional client.

## Current process

| Task | Who | How it is done today | Time spent |
|---|---|---|---|
| Morning performance report | Ops analyst | Export from order system, pivot in Sheets, screenshot to chat | every day |
| Check new orders for bad addresses | Dispatchers | Spot-check by eye when a driver complains | ad hoc, after the failure |
| Partner claim settlement | Finance | Open monthly file, look up each order, decide, type the amount | several days a month |
| "Where is order X / how many late today?" | Support, dispatchers | Ask the analyst in chat, wait | many times a day |
| Notice that something broke | Everyone | Someone sees a strange number, eventually | hours to days |

## Pain points, in the team's words

- "The report is ready at 10, the meeting is at 9."
- "We find bad pins when the driver is already lost."
- "Claims month is the worst week for finance."
- "I don't want to bother the analyst again, so I guess."

## Root causes

1. **No single source of truth.** Each task re-exports the same data and cleans it differently.
2. **No checks at the door.** Bad data is found downstream, by drivers and customers.
3. **Decisions without written rules.** Claim decisions depend on who handles the file.
4. **Questions routed to one person.** The analyst is the bottleneck for every data question.

## Opportunity ranking

Scored 1 to 5 on impact (hours saved, errors avoided, money) and effort (build time, risk).

| Opportunity | Impact | Effort | Priority | Depends on |
|---|---|---|---|---|
| Warehouse + scheduled ingestion | 4 | 3 | **Foundation** | none |
| Data quality gate | 5 | 3 | **1** | warehouse |
| Daily report bot | 4 | 2 | **2** | warehouse |
| Claim reconciliation | 4 | 2 | **3** | quality gate |
| Ops AI agent | 4 | 4 | **4** | quality gate, warehouse |

## Out of scope

- Replacing the order system or the driver app.
- Customer-facing chatbots (internal staff only in this phase).

## Open questions handed to the client

1. Which claim amount needs a human approval before payment?
2. Who owns each alert once it fires?
3. Can the agent read customer phone numbers, or should they be masked?
