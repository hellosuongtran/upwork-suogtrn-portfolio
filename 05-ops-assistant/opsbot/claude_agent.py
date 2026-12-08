"""Claude as the brain: it reads the question and calls the same approved queries.

Claude never sees the database or writes SQL. It can only call the four queries in
catalog.py, whose arguments are checked again before anything runs. Not scored in this demo:
it needs a Claude API sign-in (`ant auth login`, or ANTHROPIC_API_KEY).
"""
import json

from .catalog import DISTRICTS, METRICS, QueryError, TOOL_SCHEMAS, data_range, run

MODEL = "claude-opus-5-5"
MAX_STEPS = 6

SYSTEM = """You answer operations questions for Swiftdrop, a last-mile delivery company in Ho Chi Minh City,
for its internal staff. Today is {today}. Data is loaded from {lo} through {hi}; today's data is not loaded.
Districts: {districts}. Metrics: {metrics}.

Rules:
- Every number you give comes from a tool result in this conversation. Never estimate or round a number into a new one.
- If the question does not name a period, or the metric is unclear, ask one short question back instead of picking a default.
- You report what happened. Do not forecast and do not state causes; offer the breakdown that would help instead.
- You have no access to phone numbers, addresses or other contact details; say so if asked.
- Rates are defined only as listed; for any other rate or average, ask back and offer the count instead.
- When a comparison result has "per_day", compare per day, not totals; when it has "not_comparable", say so.
- When a result has "clipped": true, say which part of the period the data covers. Give the base count for rates.
- Reply in the asker's language (Vietnamese or English), in at most four lines. The queries you ran are added
  below your reply automatically; do not write them yourself."""


class ClaudeAgent:
    def __init__(self, con):
        import anthropic

        self.client = anthropic.Anthropic()
        self.con = con

    def ask(self, question, today):
        lo, hi = data_range(self.con)
        system = SYSTEM.format(today=today, lo=lo, hi=hi, districts=", ".join(DISTRICTS),
                               metrics="; ".join(f"{k} = {v[4]}" for k, v in METRICS.items()))
        messages = [{"role": "user", "content": question}]
        ran = []  # the queries that actually ran, cited by code rather than by the model
        for _ in range(MAX_STEPS):
            response = self.client.messages.create(
                model=MODEL, max_tokens=4000, thinking={"type": "adaptive"},
                system=system, tools=TOOL_SCHEMAS, messages=messages,
            )
            if response.stop_reason == "max_tokens":
                return "The answer was cut off; ask a narrower question."
            if response.stop_reason != "tool_use":
                text = "".join(b.text for b in response.content if b.type == "text").strip()
                return "\n".join([text] + [f"— query: {name}({args}) · data through {hi}" for name, args in ran])
            messages.append({"role": "assistant", "content": response.content})
            results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                try:
                    out = run(self.con, block.name, dict(block.input))
                    ran.append((block.name, ", ".join(f"{k}={v}" for k, v in block.input.items())))
                    results.append({"type": "tool_result", "tool_use_id": block.id,
                                    "content": json.dumps(out, default=str)})
                except QueryError as e:
                    results.append({"type": "tool_result", "tool_use_id": block.id, "content": str(e),
                                    "is_error": True})
            messages.append({"role": "user", "content": results})
        return "Stopped after too many steps; ask a narrower question."
