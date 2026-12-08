"""Deterministic checks. Each returns (outcome, rule, detail) or None.

outcome is "block", "fix" or "review". Clear cases are settled here;
only "review" rows go to the AI reviewer.
"""
import re
from datetime import datetime, timedelta

from .geo import DISTRICTS, haversine_km, in_city

PIN_FIX_KM = 5.0
PIN_REVIEW_KM = 2.5
COD_REVIEW_VND = 10_000_000
WEIGHT_MAX_KG = 500
DUP_WINDOW = timedelta(minutes=10)
HOUSE_NUMBER = re.compile(r"^\d+[A-Za-z/]*\s")


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def check_coords(row):
    lat, lng = _num(row["lat"]), _num(row["lng"])
    if lat is None or lng is None or (lat == 0 and lng == 0):
        return ("block", "missing_coords", "no usable pin")
    if not in_city(lat, lng):
        return ("block", "outside_city", f"pin at {lat:.4f},{lng:.4f} is outside the service area")
    return None


def check_pin_distance(row):
    if check_coords(row) or row["district"] not in DISTRICTS:
        return None
    lat, lng = _num(row["lat"]), _num(row["lng"])
    km = haversine_km(lat, lng, *DISTRICTS[row["district"]])
    if km > PIN_FIX_KM:
        return ("fix", "pin_far", f"pin is {km:.1f} km from {row['district']} centre")
    if km > PIN_REVIEW_KM:
        return ("review", "pin_near", f"pin is {km:.1f} km from {row['district']} centre")
    return None


def check_address(row):
    text = (row["address"] or "").strip()
    if not HOUSE_NUMBER.match(text):
        return ("review", "no_house_number", f"address has no house number: '{text}'")
    return None


def check_cod(row):
    cod = _num(row["cod_vnd"])
    if cod is None or cod < 0:
        return ("block", "cod_invalid", f"COD is {row['cod_vnd']}")
    if cod > COD_REVIEW_VND:
        return ("review", "cod_high", f"COD {cod:,.0f} VND is above {COD_REVIEW_VND:,} VND")
    return None


def check_weight(row):
    w = _num(row["weight_kg"])
    if w is None or w <= 0 or w > WEIGHT_MAX_KG:
        return ("block", "weight_invalid", f"weight is {row['weight_kg']} kg")
    return None


ROW_CHECKS = [check_coords, check_pin_distance, check_address, check_cod, check_weight]


def find_duplicates(rows):
    """Order ids that repeat an earlier order: same customer and address within the window."""
    last_seen, dups = {}, {}
    for r in sorted(rows, key=lambda r: r["created_at"]):
        key = (r["customer_id"], " ".join(r["address"].lower().split()))
        t = datetime.fromisoformat(r["created_at"])
        if key in last_seen and t - last_seen[key][0] <= DUP_WINDOW:
            dups[r["order_id"]] = last_seen[key][1]
        else:
            last_seen[key] = (t, r["order_id"])
    return dups


RANK = {"block": 3, "fix": 2, "review": 1}


def evaluate(rows):
    """Return one result per row: outcome before AI review, and every flag raised."""
    dups = find_duplicates(rows)
    results = []
    for r in rows:
        flags = [f for f in (c(r) for c in ROW_CHECKS) if f]
        if r["order_id"] in dups:
            flags.append(("block", "duplicate", f"repeats {dups[r['order_id']]} within 10 minutes"))
        outcome = max((f[0] for f in flags), key=RANK.get, default="pass")
        results.append({"row": r, "outcome": outcome, "flags": flags})
    return results
