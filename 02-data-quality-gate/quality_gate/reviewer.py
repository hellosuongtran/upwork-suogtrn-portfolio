"""Second opinion on the rows the rules could not settle.

ClaudeReviewer sends uncertain rows to Claude in batches and gets back a
verdict and a short reason per row. OfflineReviewer applies fixed heuristics,
so the demo also runs with no API access.
"""
import json

LANDMARK_WORDS = ("market", "mall", "hospital", "airport", "university", "park", "station", "tower", "centre")

SYSTEM = """You review delivery orders that automatic checks could not settle, for a last-mile
delivery company in Ho Chi Minh City. For each order decide:
- pass: a driver can deliver it as is
- fix: send back to the sender to confirm the pin or address before dispatch
- block: reject the order
Rules of thumb: a named public landmark with an entrance is a deliverable address even without a
house number, but a landmark that lies in a different district than the order states needs a fix;
an address that only makes sense to the sender ("same place as last time") needs a
fix; a pin a few km from the stated district needs a fix unless the address explains it; a high COD
amount alone is not a reason to block when the rest of the order is consistent.
Reply with one verdict per order and a reason under 20 words."""

SCHEMA = {
    "type": "object",
    "properties": {
        "verdicts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"},
                    "verdict": {"type": "string", "enum": ["pass", "fix", "block"]},
                    "reason": {"type": "string"},
                },
                "required": ["order_id", "verdict", "reason"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["verdicts"],
    "additionalProperties": False,
}


def _case(result):
    r = result["row"]
    return {
        "order_id": r["order_id"],
        "district": r["district"],
        "address": r["address"],
        "cod_vnd": r["cod_vnd"],
        "weight_kg": r["weight_kg"],
        "flags": [f"{rule}: {detail}" for _, rule, detail in result["flags"]],
    }


class OfflineReviewer:
    name = "offline heuristics"

    def review(self, results):
        out = {}
        for res in results:
            rules = {rule for _, rule, _ in res["flags"]}
            addr = res["row"]["address"].lower()
            if "pin_near" in rules:
                out[res["row"]["order_id"]] = ("fix", "pin several km from the stated district")
            elif "no_house_number" in rules and not any(w in addr for w in LANDMARK_WORDS):
                out[res["row"]["order_id"]] = ("fix", "address only the sender can interpret")
            else:
                out[res["row"]["order_id"]] = ("pass", "named landmark or consistent high-value order")
        return out


class ClaudeReviewer:
    name = "Claude (claude-opus-5-5)"

    def __init__(self, batch_size=25):
        import anthropic

        self.anthropic = anthropic
        self.client = anthropic.Anthropic()
        self.batch_size = batch_size

    def _call(self, cases):
        response = self.client.beta.messages.create(
            model="claude-opus-5-5",
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
            system=SYSTEM,
            messages=[{"role": "user", "content": json.dumps(cases, ensure_ascii=False)}],
        )
        if response.stop_reason == "refusal":
            return {}
        text = next((b.text for b in response.content if b.type == "text"), "{}")
        return {v["order_id"]: (v["verdict"], v["reason"]) for v in json.loads(text)["verdicts"]}

    def review(self, results):
        out = {}
        for i in range(0, len(results), self.batch_size):
            batch = [_case(r) for r in results[i : i + self.batch_size]]
            try:
                out.update(self._call(batch))
            except self.anthropic.APIConnectionError:
                break
            except (self.anthropic.APIStatusError, ValueError, KeyError, TypeError):
                continue  # rows in this batch stay pending and go to a person
        return out
