import io
import json
from datetime import date, timedelta

from reportbot import telegram
from reportbot.metrics import baseline, check, kpis
from reportbot.report import message


def rows(days=35, d7_failed_last=None):
    out = []
    start = date(2026, 10, 1)
    for k in range(days):
        day = (start + timedelta(days=k)).isoformat()
        for dist in ("District 1", "District 7"):
            failed = 3
            if dist == "District 7" and d7_failed_last and k == days - 1:
                failed = d7_failed_last
            out.append({"date": day, "district": dist, "orders": "100", "failed": str(failed + k % 2),
                        "on_time": "93", "avg_delivery_min": "48"})
    return out


def test_kpis_city_is_sum_of_districts():
    t = kpis(rows(1))
    assert t[("2026-10-01", "ALL")]["orders"] == 200
    assert abs(t[("2026-10-01", "ALL")]["failed_rate"] - 0.03) < 1e-9


def test_orders_baseline_uses_same_weekday():
    series = {(date(2026, 10, 1) + timedelta(days=k)).isoformat(): k for k in range(35)}
    day = "2026-11-04"
    assert baseline(series, day, "orders") == [6, 13, 20, 27]
    assert len(baseline(series, day, "failed_rate")) == 28


def test_check_needs_both_size_and_materiality():
    hist = [0.030, 0.031, 0.029, 0.030, 0.032]
    assert check(0.11, hist, "failed_rate")[0]
    assert not check(0.034, hist, "failed_rate")[0]
    assert not check(0.02, hist, "failed_rate")[0]  # fewer failures is not an alert
    assert not check(0.5, hist[:3], "failed_rate")[0]  # too little history


def test_message_quiet_and_alert():
    text, found = message(kpis(rows()), "2026-11-04")
    assert not found and "within the usual range" in text
    text, found = message(kpis(rows(d7_failed_last=12)), "2026-11-04")
    # with only two districts the city average moves too
    assert [(a["scope"], a["metric"]) for a in found] == [("ALL", "failed_rate"), ("District 7", "failed_rate")]
    assert "District 7: failed deliveries" in text


def test_send_photo_builds_multipart(tmp_path, monkeypatch):
    png = tmp_path / "c.png"
    png.write_bytes(b"\x89PNG")
    seen = {}

    def fake(req, timeout):
        seen["url"], seen["body"] = req.full_url, req.data
        return io.BytesIO(json.dumps({"ok": True}).encode())

    monkeypatch.setattr(telegram.urllib.request, "urlopen", fake)
    assert telegram.send_photo("T", "42", png, "<b>hi</b>")["ok"]
    assert seen["url"].endswith("/botT/sendPhoto")
    assert b'name="chat_id"\r\n\r\n42' in seen["body"] and b"\x89PNG" in seen["body"]


def test_caption_fits_telegram_and_escapes_names():
    t = kpis(rows(d7_failed_last=12))
    for key in list(t):
        if key[0] == "2026-11-04":
            t[key] = dict(t[key], orders=1, failed_rate=0.9, on_time_rate=0.1, avg_delivery_min=200)
    t[("2026-11-04", "Q1 & <Q3>")] = t[("2026-11-04", "District 1")]
    for d, s in list(t):
        if s == "District 1":
            t[(d, "Q1 & <Q3>")] = t[(d, s)]
    text, found = message(t, "2026-11-04")
    assert len(found) > 6 and len(text) <= 1024 and "more, full list" in text
    assert "<Q3>" not in text


def test_zero_order_district_does_not_crash():
    r = rows(1)
    r[0]["orders"], r[0]["failed"], r[0]["on_time"] = "0", "0", "0"
    assert kpis(r)[("2026-10-01", "District 1")]["orders"] == 0
