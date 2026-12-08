from datetime import date

from reconcile.parse import amount, claim_type, filed_on, order_id
from reconcile.policy import LIABILITY_CAP, decide, tariff
from reconcile.sheets import COLUMNS, to_values


def order(**kw):
    base = {
        "order_id": "SD200001", "created_at": "2026-11-10T09:00", "service": "same_day",
        "distance_km": "6.0", "weight_kg": "3.0", "fee_vnd": str(tariff(6.0, 3.0)),
        "cod_vnd": "500000", "declared_value_vnd": "800000", "status": "delivered",
        "delivered_at": "2026-11-10T15:00", "pod": "yes", "damage_report": "no",
    }
    base.update(kw)
    return base


def claim(kind, claimed, filed=date(2026, 11, 12), no="CL-1"):
    return {"claim_no": no, "order_id": "SD200001", "type": kind, "type_text": kind,
            "claimed_vnd": claimed, "filed_on": filed}


def test_parsers():
    assert order_id(" sd200123 ") == "SD200123"
    assert order_id("Đơn SD-200123") == "SD200123"
    assert amount("1.200.000") == amount("1,200,000 VND") == amount("1.200.000đ") == 1_200_000
    assert amount("xem file") is None
    assert filed_on("05/12/2026") == filed_on("2026-12-05") == date(2026, 12, 5)
    assert claim_type("COD chưa đối soát") == "cod_missing"
    assert claim_type("Hàng bể vỡ") == "damaged"
    assert claim_type("Khác - xem file đính kèm") is None


def test_cod_full_partial_none():
    o = order()
    assert decide(claim("cod_missing", 500000), o, 500000, {})[0] == "reject"
    assert decide(claim("cod_missing", 500000), o, 300000, {})[:2] == ("partial", 200000)
    assert decide(claim("cod_missing", 500000), o, 0, {})[:2] == ("approve", 500000)
    assert decide(claim("cod_missing", 500000), order(status="returned"), 0, {})[0] == "reject"


def test_lost_capped():
    v, amt, _ = decide(claim("lost", 5_000_000), order(status="lost", declared_value_vnd="5000000"), 0, {})
    assert (v, amt) == ("partial", LIABILITY_CAP)


def test_damage_window():
    o = order()
    assert decide(claim("damaged", 800000, date(2026, 11, 11)), o, 0, {})[:2] == ("partial", 400000)
    assert decide(claim("damaged", 800000, date(2026, 11, 20)), o, 0, {})[0] == "reject"
    assert decide(claim("damaged", 800000), order(damage_report="yes"), 0, {})[:2] == ("approve", 800000)


def test_late_and_overcharge():
    fee = tariff(6.0, 3.0)
    assert decide(claim("late", fee), order(delivered_at="2026-11-11T08:00"), 0, {})[:2] == ("approve", fee)
    assert decide(claim("late", fee), order(), 0, {})[0] == "reject"
    assert decide(claim("overcharge", 20000), order(fee_vnd=str(fee + 20000)), 0, {})[:2] == ("approve", 20000)


def test_window_duplicate_and_unreadable():
    seen = {}
    assert decide(claim("lost", 1, date(2026, 12, 30)), order(status="lost"), 0, {})[0] == "reject"
    decide(claim("lost", 800000, no="CL-1"), order(status="lost"), 0, seen)
    assert decide(claim("lost", 800000, no="CL-2"), order(status="lost"), 0, seen)[2] == "duplicate of claim CL-1"
    c = claim(None, 1)
    assert decide(c, order(), 0, {})[0] == "needs_review"
    assert decide(claim("lost", None), order(), 0, {})[0] == "needs_review"
    assert decide(claim("lost", 1), None, 0, {})[0] == "reject"


def test_sheet_values():
    row = {c: "x" for c in COLUMNS} | {"approved_vnd": "1000", "Claim No": "CL-2"}
    vals = to_values([row, row | {"Claim No": "CL-1"}])
    assert vals[0] == COLUMNS and vals[1][0] == "CL-1" and vals[1][6] == 1000


def test_parser_refuses_to_guess():
    assert amount("4,891,000.00 VND") == 4_891_000
    for bad in ("1,5 triệu", "1tr5", "500k", "1.20.000", "12,34"):
        assert amount(bad) is None, bad
    assert order_id("SD2026351") is None
    assert order_id("Đơn SD202635 / SD202636") is None
    assert claim_type("Không mất hàng") is None
    assert claim_type("Giao trễ, hàng hư hỏng") is None
    assert claim_type("Hang be vo") == "damaged"
    assert claim_type("COD not received") == "cod_missing"


def test_claim_dated_before_order_or_delivery():
    assert decide(claim("lost", 1, date(2026, 3, 11)), order(status="lost"), 0, {})[0] == "needs_review"
    o = order(created_at="2026-11-10T09:00", delivered_at="2026-11-20T09:00")
    assert decide(claim("damaged", 800000, date(2026, 11, 15)), o, 0, {})[0] == "reject"
