from quality_gate.geo import DISTRICTS, haversine_km, offset
from quality_gate.reviewer import OfflineReviewer
from quality_gate.rules import evaluate, find_duplicates

D1 = DISTRICTS["District 1"]


def order(**kw):
    base = {
        "order_id": "SD1",
        "created_at": "2026-11-02T08:00",
        "customer_id": "c_0001",
        "district": "District 1",
        "address": "12 Le Loi Street",
        "lat": str(D1[0]),
        "lng": str(D1[1]),
        "cod_vnd": "150000",
        "weight_kg": "2.0",
    }
    base.update(kw)
    return base


def outcome(**kw):
    return evaluate([order(**kw)])[0]["outcome"]


def test_haversine_round_trip():
    lat, lng = offset(*D1, 3.0, 90)
    assert abs(haversine_km(*D1, lat, lng) - 3.0) < 0.01


def test_clean_order_passes():
    assert outcome() == "pass"


def test_missing_and_zero_coords_block():
    assert outcome(lat="", lng="") == "block"
    assert outcome(lat="0", lng="0") == "block"


def test_outside_city_blocks():
    assert outcome(lat="21.02", lng="105.83") == "block"


def test_pin_distance_bands():
    near = offset(*D1, 3.5, 0)
    far = offset(*D1, 8.0, 0)
    assert outcome(lat=str(near[0]), lng=str(near[1])) == "review"
    assert outcome(lat=str(far[0]), lng=str(far[1])) == "fix"


def test_address_without_house_number_goes_to_review():
    assert outcome(address="Ben Thanh Market, Le Loi gate") == "review"


def test_cod_and_weight():
    assert outcome(cod_vnd="-1000") == "block"
    assert outcome(cod_vnd="15000000") == "review"
    assert outcome(weight_kg="0") == "block"
    assert outcome(weight_kg="900") == "block"


def test_duplicate_within_window_only():
    a = order(order_id="A", created_at="2026-11-02T08:00")
    b = order(order_id="B", created_at="2026-11-02T08:05")
    c = order(order_id="C", created_at="2026-11-02T09:00")
    assert find_duplicates([a, b, c]) == {"B": "A"}


def test_block_outranks_review():
    assert outcome(address="somewhere", cod_vnd="-5") == "block"


def test_offline_reviewer_landmark_vs_vague():
    rows = [order(order_id="L", address="Ben Thanh Market, Le Loi gate"), order(order_id="V", address="same place as last time")]
    res = [r for r in evaluate(rows) if r["outcome"] == "review"]
    got = OfflineReviewer().review(res)
    assert got["L"][0] == "pass"
    assert got["V"][0] == "fix"
