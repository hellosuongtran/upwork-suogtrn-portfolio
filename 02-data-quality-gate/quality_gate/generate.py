"""Generate synthetic Swiftdrop orders with known, injected defects.

orders.csv is what the gate sees. labels.csv holds the injected defect and the
verdict a careful reviewer should reach, so the gate can be scored.
"""
import argparse
import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

from .geo import DISTRICTS, offset

STREETS = [
    "Nguyen Hue", "Le Loi", "Hai Ba Trung", "Dien Bien Phu", "Cach Mang Thang Tam",
    "Vo Van Tan", "Nguyen Thi Minh Khai", "Tran Hung Dao", "Phan Xich Long", "Nguyen Van Linh",
]
LANDMARKS = {
    "Ben Thanh Market, Le Loi gate": "District 1",
    "Saigon Centre mall, basement parking": "District 1",
    "Cho Ray Hospital, emergency entrance": "District 5",
    "Tan Son Nhat airport, domestic terminal": "Tan Binh",
    "Ho Chi Minh City University of Science, main gate": "District 5",
    "Tao Dan Park, north gate": "District 1",
}
VAGUE = [
    "near the big tree, ask locals", "same place as last time", "alley behind the cafe",
    "call me when you arrive", "opposite the yellow house",
]
VAGUE_WITH_KEYWORD = [
    "near the market, ask for Mrs Lan", "behind the hospital somewhere",
    "the park near my house", "next to a mall, will call",
]

# defect -> (share of orders, verdict a careful reviewer should reach)
DEFECTS = {
    "missing_coords": (0.015, "block"),
    "outside_city": (0.010, "block"),
    "pin_far": (0.020, "fix"),
    "pin_near": (0.020, "fix"),
    "vague_address": (0.020, "fix"),
    "landmark_address": (0.015, "pass"),
    "landmark_wrong_district": (0.010, "fix"),
    "vague_with_keyword": (0.010, "fix"),
    "edge_pin_explained": (0.010, "pass"),
    "duplicate": (0.015, "block"),
    "cod_negative": (0.005, "block"),
    "cod_high_legit": (0.010, "pass"),
    "bad_weight": (0.010, "block"),
}


def street_address(rng):
    return f"{rng.randint(1, 450)} {rng.choice(STREETS)} Street"


def make_orders(n, seed):
    rng = random.Random(seed)
    start = datetime(2026, 11, 2, 7, 0)
    names = list(DISTRICTS)
    orders, labels = [], []
    for i in range(n):
        district = rng.choice(names)
        clat, clng = DISTRICTS[district]
        lat, lng = offset(clat, clng, rng.uniform(0, 1.8), rng.uniform(0, 360))
        row = {
            "order_id": f"SD{100000 + i}",
            "created_at": start + timedelta(minutes=rng.randint(0, 12 * 60)),
            "customer_id": f"c_{rng.randint(1, 900):04d}",
            "district": district,
            "address": street_address(rng),
            "lat": round(lat, 6),
            "lng": round(lng, 6),
            "cod_vnd": 0 if rng.random() < 0.4 else rng.randint(50, 3000) * 1000,
            "weight_kg": round(rng.uniform(0.2, 25), 1),
        }
        defect, expected = "none", "pass"
        roll, acc = rng.random(), 0.0
        for name, (share, verdict) in DEFECTS.items():
            acc += share
            if roll < acc:
                defect, expected = name, verdict
                break
        apply_defect(row, defect, rng, orders)
        orders.append(row)
        labels.append({"order_id": row["order_id"], "defect": defect, "expected": expected})
    return orders, labels


def apply_defect(row, defect, rng, previous):
    clat, clng = DISTRICTS[row["district"]]
    if defect == "missing_coords":
        row["lat"], row["lng"] = ("", "") if rng.random() < 0.5 else (0.0, 0.0)
    elif defect == "outside_city":
        row["lat"], row["lng"] = round(rng.uniform(21.0, 21.05), 6), round(rng.uniform(105.8, 105.85), 6)
    elif defect in ("pin_far", "pin_near"):
        km = rng.uniform(6, 15) if defect == "pin_far" else rng.uniform(3, 4.8)
        lat, lng = offset(clat, clng, km, rng.uniform(0, 360))
        row["lat"], row["lng"] = round(lat, 6), round(lng, 6)
    elif defect == "vague_address":
        row["address"] = rng.choice(VAGUE)
    elif defect == "landmark_address":
        name = rng.choice(list(LANDMARKS))
        row["address"], row["district"] = name, LANDMARKS[name]
        lat, lng = offset(*DISTRICTS[row["district"]], rng.uniform(0, 1.5), rng.uniform(0, 360))
        row["lat"], row["lng"] = round(lat, 6), round(lng, 6)
    elif defect == "landmark_wrong_district":
        name = rng.choice(list(LANDMARKS))
        row["address"] = name
        row["district"] = rng.choice([d for d in DISTRICTS if d != LANDMARKS[name]])
        lat, lng = offset(*DISTRICTS[row["district"]], rng.uniform(0, 1.5), rng.uniform(0, 360))
        row["lat"], row["lng"] = round(lat, 6), round(lng, 6)
    elif defect == "vague_with_keyword":
        row["address"] = rng.choice(VAGUE_WITH_KEYWORD)
    elif defect == "edge_pin_explained":
        lat, lng = offset(clat, clng, rng.uniform(3, 4.5), rng.uniform(0, 360))
        row["lat"], row["lng"] = round(lat, 6), round(lng, 6)
        row["address"] = f"{rng.randint(1, 450)} {rng.choice(STREETS)} Street, building on the {row['district']} boundary, confirmed by phone"
    elif defect == "duplicate" and previous:
        src = rng.choice(previous[-50:])
        for k in ("customer_id", "district", "address", "lat", "lng", "cod_vnd", "weight_kg"):
            row[k] = src[k]
        row["created_at"] = src["created_at"] + timedelta(minutes=rng.randint(1, 8))
    elif defect == "cod_negative":
        row["cod_vnd"] = -rng.randint(10, 500) * 1000
    elif defect == "cod_high_legit":
        row["cod_vnd"] = rng.randint(12, 30) * 1_000_000
    elif defect == "bad_weight":
        row["weight_kg"] = rng.choice([0, -1.0, round(rng.uniform(600, 2000), 0)])


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k: (v.isoformat(timespec="minutes") if isinstance(v, datetime) else v) for k, v in r.items()})


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=int, default=2000)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--out", default="data")
    a = p.parse_args()
    orders, labels = make_orders(a.n, a.seed)
    orders.sort(key=lambda r: r["created_at"])
    write_csv(Path(a.out) / "orders.csv", orders)
    write_csv(Path(a.out) / "labels.csv", labels)
    print(f"wrote {len(orders)} orders to {a.out}/")


if __name__ == "__main__":
    main()
