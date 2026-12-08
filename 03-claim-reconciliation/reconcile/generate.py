"""Generate a month of synthetic Swiftdrop orders, the COD remittance ledger, and a
partner claim file written the way partners write them. labels.csv holds the verdict
and amount each claim should get, set per scenario rather than by running the policy."""
import argparse
import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

from .policy import DAMAGE_NO_REPORT_SHARE, LIABILITY_CAP, deadline, tariff

TYPE_TEXT = {
    "cod_missing": ["COD chưa đối soát", "Chưa nhận tiền COD", "COD not received", "cod missing"],
    "lost": ["Thất lạc", "Mất hàng", "Lost parcel"],
    "damaged": ["Hàng bể vỡ", "Hư hỏng", "Damaged"],
    "late": ["Giao trễ", "Trễ SLA", "Late delivery"],
    "overcharge": ["Tính sai cước", "Sai phí", "Overcharged"],
}

# scenario -> (claim type, share of claims)
SCENARIOS = {
    "cod_not_remitted": ("cod_missing", 0.08),
    "cod_partial": ("cod_missing", 0.05),
    "cod_remitted": ("cod_missing", 0.08),
    "cod_returned": ("cod_missing", 0.03),
    "lost_real": ("lost", 0.06),
    "lost_but_delivered": ("lost", 0.05),
    "damaged_reported": ("damaged", 0.06),
    "damaged_quick_no_report": ("damaged", 0.04),
    "damaged_late_no_report": ("damaged", 0.04),
    "late_real": ("late", 0.10),
    "late_false": ("late", 0.07),
    "overcharged": ("overcharge", 0.08),
    "overcharge_false": ("overcharge", 0.06),
    "order_not_found": ("any", 0.04),
    "filed_late": ("any", 0.04),
    "duplicate": ("any", 0.05),
    "unknown_type": ("none", 0.03),
    "unreadable_amount": ("any", 0.04),
}


def make_orders(n, rng):
    start = datetime(2026, 11, 1, 7, 0)
    orders = []
    for i in range(n):
        created = start + timedelta(days=rng.randint(0, 29), minutes=rng.randint(0, 13 * 60))
        service = rng.choice(["same_day", "same_day", "next_day"])
        km, kg = round(rng.uniform(1, 20), 1), round(rng.uniform(0.3, 20), 1)
        o = {
            "order_id": f"SD{200000 + i}",
            "created_at": created.isoformat(timespec="minutes"),
            "service": service,
            "distance_km": km,
            "weight_kg": kg,
            "fee_vnd": tariff(km, kg),
            "cod_vnd": 0 if rng.random() < 0.4 else rng.randint(50, 4000) * 1000,
            "declared_value_vnd": rng.randint(100, 5000) * 1000,
            "status": "delivered",
            "delivered_at": "",
            "pod": "yes",
            "damage_report": "no",
        }
        due = deadline(o)
        o["delivered_at"] = min(due - timedelta(minutes=5), created + timedelta(hours=rng.uniform(1, 30))).isoformat(timespec="minutes")
        orders.append(o)
    return orders


def render_id(oid, rng):
    n = oid[2:]
    return rng.choice([oid, f" {oid.lower()} ", f"SD-{n}", f"Đơn {oid}", oid])


def render_amount(a, rng):
    return rng.choice([f"{a:,}".replace(",", "."), f"{a:,} VND", str(a), f"{a:,}đ"])


def render_date(d, rng):
    return d.strftime("%d/%m/%Y") if rng.random() < 0.7 else d.isoformat()


def build(n_orders, n_claims, seed):
    rng = random.Random(seed)
    orders = make_orders(n_orders, rng)
    remit = {o["order_id"]: o["cod_vnd"] for o in orders if o["cod_vnd"]}
    pool = orders[:]
    rng.shuffle(pool)
    claims, labels = [], []

    def take(cond):
        for i, o in enumerate(pool):
            if cond(o):
                return pool.pop(i)
        raise RuntimeError("order pool exhausted")

    def delivered_day(o):
        return datetime.fromisoformat(o["delivered_at"]).date()

    def created_day(o):
        return datetime.fromisoformat(o["created_at"]).date()

    names, weights = list(SCENARIOS), [s for _, s in SCENARIOS.values()]
    for _ in range(n_claims):
        sc = rng.choices(names, weights)[0]
        kind = SCENARIOS[sc][0]
        if kind == "any":
            kind = rng.choice(list(TYPE_TEXT))
        expected, owed = "reject", 0
        o = None
        readable = [i for i, l in enumerate(labels) if l["expected"] != "needs_review"]
        if sc == "duplicate" and readable:
            src = claims[rng.choice(readable)]
            later = src["_filed"] + timedelta(days=rng.randint(1, 3))
            claims.append(dict(src, **{"Ngay gui": render_date(later, rng), "_filed": later}))
            labels.append({"scenario": sc, "expected": "reject", "expected_vnd": 0})
            continue
        if sc == "order_not_found":
            oid = f"SD{900000 + rng.randint(0, 99999)}"
            filed = datetime(2026, 12, 1).date() + timedelta(days=rng.randint(0, 10))
            claimed = rng.randint(20, 2000) * 1000
        else:
            if kind == "cod_missing":
                o = take(lambda o: o["cod_vnd"] > 0)
            else:
                o = take(lambda o: True)
            oid = o["order_id"]
            filed = delivered_day(o) + timedelta(days=rng.randint(1, 10))
            claimed = o["declared_value_vnd"]
            if sc == "cod_not_remitted":
                remit.pop(oid)
                claimed, owed = o["cod_vnd"], o["cod_vnd"]
            elif sc == "cod_partial":
                short = int(o["cod_vnd"] * rng.uniform(0.2, 0.5) / 1000) * 1000 or 1000
                remit[oid] = o["cod_vnd"] - short
                claimed, owed = o["cod_vnd"], short
            elif sc == "cod_remitted":
                claimed = o["cod_vnd"]
            elif sc == "cod_returned":
                o.update(status="returned", delivered_at="", pod="no")
                remit.pop(oid)
                claimed = o["cod_vnd"]
                filed = created_day(o) + timedelta(days=rng.randint(2, 10))
            elif sc == "lost_real":
                o.update(status="lost", delivered_at="", pod="no")
                remit.pop(oid, None)
                owed = min(claimed, LIABILITY_CAP)
                filed = created_day(o) + timedelta(days=rng.randint(3, 12))
            elif sc == "damaged_reported":
                o["damage_report"] = "yes"
                owed = min(claimed, LIABILITY_CAP)
            elif sc == "damaged_quick_no_report":
                filed = delivered_day(o) + timedelta(days=rng.randint(0, 2))
                owed = int(min(claimed, LIABILITY_CAP) * DAMAGE_NO_REPORT_SHARE)
            elif sc == "damaged_late_no_report":
                filed = delivered_day(o) + timedelta(days=rng.randint(5, 15))
            elif sc == "late_real":
                o["delivered_at"] = (deadline(o) + timedelta(hours=rng.uniform(1, 10))).isoformat(timespec="minutes")
                filed = delivered_day(o) + timedelta(days=rng.randint(1, 10))
                claimed, owed = o["fee_vnd"], o["fee_vnd"]
            elif sc == "late_false":
                claimed = o["fee_vnd"]
            elif sc == "overcharged":
                extra = rng.randint(5, 40) * 1000
                o["fee_vnd"] += extra
                claimed, owed = extra, extra
            elif sc == "overcharge_false":
                claimed = rng.randint(10, 30) * 1000
            elif sc == "filed_late":
                filed = created_day(o) + timedelta(days=rng.randint(35, 50))
            if owed:
                expected = "approve" if owed >= claimed else "partial"
                owed = min(owed, claimed)
        text = "Khác - xem file đính kèm" if sc == "unknown_type" else rng.choice(TYPE_TEXT[kind])
        amount = "xem file" if sc == "unreadable_amount" else render_amount(claimed, rng)
        if sc in ("unknown_type", "unreadable_amount"):
            expected, owed = "needs_review", 0
        claims.append({"Ma don": render_id(oid, rng), "Loai claim": text, "So tien": amount,
                       "Ngay gui": render_date(filed, rng), "_filed": filed})
        labels.append({"scenario": sc, "expected": expected, "expected_vnd": owed})

    order = sorted(range(len(claims)), key=lambda i: claims[i]["_filed"])
    out_claims, out_labels = [], []
    for k, i in enumerate(order, 1):
        c = {"Claim No": f"CL-{k:04d}", **{h: claims[i][h] for h in ("Ma don", "Loai claim", "So tien", "Ngay gui")}}
        out_claims.append(c)
        out_labels.append({"claim_no": c["Claim No"], **labels[i]})
    ledger = [{"order_id": oid, "remitted_vnd": v} for oid, v in remit.items()]
    return orders, ledger, out_claims, out_labels


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--orders", type=int, default=3000)
    p.add_argument("--claims", type=int, default=400)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--out", default="data")
    a = p.parse_args()
    orders, ledger, claims, labels = build(a.orders, a.claims, a.seed)
    out = Path(a.out)
    write_csv(out / "orders.csv", orders)
    write_csv(out / "remittance.csv", ledger)
    write_csv(out / "partner_claims.csv", claims)
    write_csv(out / "labels.csv", labels)
    print(f"wrote {len(orders)} orders, {len(ledger)} remittances, {len(claims)} claims to {out}/")


if __name__ == "__main__":
    main()
