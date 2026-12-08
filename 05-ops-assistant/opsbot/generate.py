"""Sixty days of synthetic Swiftdrop orders in a small SQLite warehouse.

The tables hold phone numbers on purpose: the assistant must never be able to read them.
"""
import argparse
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

DISTRICTS = {"District 1": 260, "District 3": 190, "District 7": 230, "Binh Thanh": 240, "Tan Binh": 210, "Thu Duc": 280}
WEEKDAY = [1.08, 1.03, 1.0, 1.0, 1.05, 0.95, 0.78]  # Mon..Sun
END = date(2026, 11, 26)
DAYS = 60
DRIVERS_PER_DISTRICT = 25

SCHEMA = """
CREATE TABLE drivers (driver_id TEXT PRIMARY KEY, home_district TEXT, phone TEXT, joined_date TEXT);
CREATE TABLE orders (
    order_id TEXT PRIMARY KEY, created_date TEXT, district TEXT, driver_id TEXT,
    status TEXT CHECK (status IN ('delivered', 'failed', 'cancelled')),
    on_time INTEGER, delivery_min REAL, cod_vnd INTEGER, recipient_phone TEXT
);
CREATE INDEX orders_date ON orders (created_date);
"""


def phone(rng):
    return "09" + "".join(str(rng.randint(0, 9)) for _ in range(8))


def build(path, seed=5):
    rng = random.Random(seed)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    drivers = {}
    n = 0
    for dist in DISTRICTS:
        drivers[dist] = []
        for _ in range(DRIVERS_PER_DISTRICT):
            n += 1
            did = f"DRV{n:03d}"
            skill = rng.gauss(0, 0.012)
            drivers[dist].append((did, rng.uniform(0.5, 1.5), skill))
            con.execute("INSERT INTO drivers VALUES (?,?,?,?)",
                        (did, dist, phone(rng), (END - timedelta(days=rng.randint(70, 900))).isoformat()))
    rows, oid = [], 100000
    start = END - timedelta(days=DAYS - 1)
    for k in range(DAYS):
        day = start + timedelta(days=k)
        for dist, base in DISTRICTS.items():
            volume = int(round(base * WEEKDAY[day.weekday()] * (1 + 0.002 * k) * rng.gauss(1, 0.05)))
            fail_p = 0.045 if dist == "District 7" else 0.03
            if dist == "District 7" and day == END:
                fail_p = 0.11  # an incident on the last day
            pool, weights = drivers[dist], [w for _, w, _ in drivers[dist]]
            for _ in range(volume):
                did, _, skill = rng.choices(pool, weights)[0]
                r = rng.random()
                if r < 0.04:
                    status, did_, on_time, minutes, cod = "cancelled", None, None, None, 0
                else:
                    did_ = did
                    status = "failed" if rng.random() < max(0.005, fail_p + skill) else "delivered"
                    minutes = round(max(12.0, rng.gauss(44, 11)), 1) if status == "delivered" else None
                    on_time = int(minutes <= 60) if minutes is not None else None
                    cod = 0 if rng.random() < 0.4 else rng.randint(50, 3000) * 1000
                rows.append((f"SD{oid}", day.isoformat(), dist, did_, status, on_time, minutes, cod, phone(rng)))
                oid += 1
    con.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    return len(rows)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=5)
    p.add_argument("--db", default="data/ops.db")
    a = p.parse_args()
    n = build(Path(a.db), a.seed)
    print(f"wrote {n} orders, {start_end()} to {a.db}")


def start_end():
    return f"{(END - timedelta(days=DAYS - 1)).isoformat()} to {END.isoformat()}"


if __name__ == "__main__":
    main()
