"""The company's claim policy. Each claim type has one function that returns
(amount owed in VND, reason). The verdict follows from owed versus claimed."""
from datetime import date, datetime, time, timedelta

BASE_FEE = 15_000
PER_KM = 5_000
FREE_KM = 2
PER_KG = 3_000
FREE_KG = 5
LIABILITY_CAP = 3_000_000
DAMAGE_NO_REPORT_SHARE = 0.5
DAMAGE_REPORT_DAYS = 2
FILING_WINDOW_DAYS = 30


def tariff(distance_km, weight_kg):
    km = max(0.0, distance_km - FREE_KM)
    kg = max(0.0, weight_kg - FREE_KG)
    return int(round((BASE_FEE + PER_KM * km + PER_KG * kg) / 1000) * 1000)


def deadline(order):
    created = datetime.fromisoformat(order["created_at"])
    days = 0 if order["service"] == "same_day" else 1
    return datetime.combine(created.date() + timedelta(days=days), time(23, 59))


def cod_missing(order, claim, remitted):
    cod = int(order["cod_vnd"])
    if order["status"] != "delivered" or cod == 0:
        return 0, f"no COD was collected (status {order['status']}, COD {cod:,})"
    owed = cod - remitted
    if owed <= 0:
        return 0, f"COD {cod:,} remitted in full"
    if remitted:
        return owed, f"COD {cod:,}, remitted {remitted:,}, short {owed:,}"
    return owed, f"COD {cod:,} collected and not remitted"


def lost(order, claim, remitted):
    if order["status"] == "lost":
        owed = min(int(order["declared_value_vnd"]), LIABILITY_CAP)
        return owed, f"parcel lost; declared {int(order['declared_value_vnd']):,}, cap {LIABILITY_CAP:,}"
    if order["status"] == "delivered" and order["pod"] == "yes":
        return 0, f"delivered {order['delivered_at']} with proof of delivery"
    return 0, f"status is {order['status']}, not lost"


def damaged(order, claim, remitted):
    if order["status"] != "delivered":
        return 0, f"status is {order['status']}, parcel never delivered"
    value = min(int(order["declared_value_vnd"]), LIABILITY_CAP)
    if order["damage_report"] == "yes":
        return value, "damage recorded by the driver at delivery"
    delivered = datetime.fromisoformat(order["delivered_at"]).date()
    if claim["filed_on"] < delivered:
        return 0, "claim dated before the parcel was delivered"
    if (claim["filed_on"] - delivered).days <= DAMAGE_REPORT_DAYS:
        return int(value * DAMAGE_NO_REPORT_SHARE), f"no driver report, filed within {DAMAGE_REPORT_DAYS} days: half of {value:,}"
    return 0, f"no driver report and filed more than {DAMAGE_REPORT_DAYS} days after delivery"


def late(order, claim, remitted):
    if order["status"] != "delivered":
        return 0, f"status is {order['status']}"
    due = deadline(order)
    got = datetime.fromisoformat(order["delivered_at"])
    if got > due:
        return int(order["fee_vnd"]), f"delivered {got:%d/%m %H:%M}, due {due:%d/%m %H:%M}: fee refunded"
    return 0, f"delivered {got:%d/%m %H:%M}, within SLA ({due:%d/%m %H:%M})"


def overcharge(order, claim, remitted):
    right = tariff(float(order["distance_km"]), float(order["weight_kg"]))
    billed = int(order["fee_vnd"])
    if billed > right:
        return billed - right, f"billed {billed:,}, tariff {right:,}"
    return 0, f"billed {billed:,} matches tariff {right:,}"


RULES = {"cod_missing": cod_missing, "lost": lost, "damaged": damaged, "late": late, "overcharge": overcharge}


def decide(claim, order, remitted, seen):
    """Return (verdict, approved_vnd, reason)."""
    if claim["type"] is None:
        return "needs_review", 0, f"claim type not recognised: '{claim['type_text']}'"
    if claim["order_id"] is None or claim["claimed_vnd"] is None or claim["filed_on"] is None:
        return "needs_review", 0, "order id, amount or date could not be read"
    if order is None:
        return "reject", 0, f"order {claim['order_id']} not found"
    key = (claim["order_id"], claim["type"])
    if key in seen:
        return "reject", 0, f"duplicate of claim {seen[key]}"
    seen[key] = claim["claim_no"]
    created = datetime.fromisoformat(order["created_at"]).date()
    if claim["filed_on"] < created:
        return "needs_review", 0, f"claim dated {claim['filed_on']:%d/%m/%Y}, before the order on {created:%d/%m/%Y}"
    if (claim["filed_on"] - created).days > FILING_WINDOW_DAYS:
        return "reject", 0, f"filed {(claim['filed_on'] - created).days} days after the order, window is {FILING_WINDOW_DAYS}"
    owed, reason = RULES[claim["type"]](order, claim, remitted)
    approved = min(owed, claim["claimed_vnd"])
    if approved <= 0:
        return "reject", 0, reason
    if approved < claim["claimed_vnd"]:
        return "partial", approved, reason
    return "approve", approved, reason
