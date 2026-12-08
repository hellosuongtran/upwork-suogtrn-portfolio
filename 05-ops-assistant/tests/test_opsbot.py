import sqlite3
import sys
import types
from datetime import date

import pytest

from opsbot import generate
from opsbot.answer import reply
from opsbot.catalog import METRICS, QueryError, connect, metric_breakdown, metric_total, run
from opsbot.evaluate import py_value
from opsbot.router import route

TODAY = date(2026, 11, 27)


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    path = tmp_path_factory.mktemp("db") / "ops.db"
    generate.build(path)
    return connect(path)


@pytest.fixture(scope="module")
def orders(con):
    cur = con.execute("SELECT order_id, created_date, district, driver_id, status, on_time, delivery_min, cod_vnd FROM orders")
    cols = [c[0] for c in cur.description]
    return [dict(zip(cols, r)) for r in cur]


@pytest.mark.parametrize("metric", list(METRICS))
@pytest.mark.parametrize("district", [None, "District 7"])
def test_sql_matches_plain_python(con, orders, metric, district):
    res = metric_total(con, metric, "2026-11-16", "2026-11-22", district)
    want = py_value(orders, metric, "2026-11-16", "2026-11-22", district)
    assert res["value"] == pytest.approx(want)


def test_database_is_read_only(con):
    with pytest.raises(sqlite3.OperationalError):
        con.execute("DELETE FROM orders")


def test_values_cannot_become_sql(con):
    with pytest.raises(QueryError):
        metric_total(con, "orders) FROM orders; DROP TABLE orders; --", "2026-11-01", "2026-11-02")
    with pytest.raises(QueryError):
        metric_total(con, "orders", "2026-11-01", "2026-11-02", district="x' OR '1'='1")
    with pytest.raises(QueryError):
        run(con, "metric_total", {"metric": "orders", "start": "2026-11-01", "end": "2026-11-02", "sql": "SELECT 1"})


def test_no_query_reads_contact_details(con):
    calls = [("metric_total", {"metric": m, "start": "2026-11-20", "end": "2026-11-26"}) for m in METRICS]
    calls += [("metric_breakdown", {"metric": "orders", "group_by": g, "start": "2026-11-20", "end": "2026-11-26"})
              for g in ("district", "day", "driver")]
    calls.append(("order_status", {"order_id": "SD100001"}))
    for tool, args in calls:
        assert "phone" not in run(con, tool, args)["sql"]


def test_driver_rates_need_enough_orders(con):
    res = metric_breakdown(con, "failed_rate", "driver", "2026-11-26", "2026-11-26")
    assert res["min_base"] == 20 and all(r["base"] >= 20 for r in res["rows"])


def test_router_refuses_and_asks_back():
    assert route("phone number of the recipient of SD100245", TODAY)["kind"] == "refuse"
    assert route("orders today", TODAY)["reason"] == "today_not_loaded"
    assert route("how many orders", TODAY)["need"] == "period"
    # a place it cannot read must not fall back to the whole city
    assert route("orders yesterday in district twelve-ish", TODAY)["kind"] == "clarify"
    assert route("orders in District 9 last week", TODAY)["reason"] == "unknown_district"


def test_router_reads_vietnamese_and_ranges():
    r = route("Tỉ lệ giao thất bại quận 7 tuần trước", TODAY)
    assert r["lang"] == "vi" and r["args"] == {"metric": "failed_rate", "start": "2026-11-16", "end": "2026-11-22",
                                                "district": "District 7"}
    r = route("failed deliveries from 10/11 to 15/11", TODAY)
    assert r["args"] == {"metric": "failed", "start": "2026-11-10", "end": "2026-11-15"}


def test_unequal_periods_are_compared_per_day(con):
    text = reply(con, route("compare orders this week vs last week", TODAY))
    assert "4 vs 7 days" in text and "per day" in text


def test_claude_loop_hands_back_results_and_errors(con, monkeypatch):
    class Block(types.SimpleNamespace):
        pass

    turns = [
        types.SimpleNamespace(stop_reason="tool_use", content=[
            Block(type="tool_use", id="a", name="metric_total",
                  input={"metric": "orders", "start": "2026-11-26", "end": "2026-11-26"}),
            Block(type="tool_use", id="b", name="metric_total",
                  input={"metric": "revenue", "start": "2026-11-26", "end": "2026-11-26"})]),
        types.SimpleNamespace(stop_reason="end_turn", content=[Block(type="text", text="1,600 orders.")]),
    ]
    seen = []

    class Messages:
        def create(self, **kw):
            seen.append(kw["messages"][-1])
            return turns.pop(0)

    fake = types.ModuleType("anthropic")
    fake.Anthropic = lambda: types.SimpleNamespace(messages=Messages())
    monkeypatch.setitem(sys.modules, "anthropic", fake)
    from opsbot.claude_agent import ClaudeAgent

    text = ClaudeAgent(con).ask("orders yesterday?", TODAY)
    # the query line is written by code from what actually ran, not by the model
    assert text.splitlines()[0] == "1,600 orders."
    assert "— query: metric_total(metric=orders, start=2026-11-26, end=2026-11-26) · data through" in text
    results = seen[-1]["content"]
    assert results[0]["tool_use_id"] == "a" and "is_error" not in results[0]
    assert results[1]["is_error"] and "unknown metric" in results[1]["content"]


def test_words_it_cannot_place_are_asked_back():
    for q in ("orders in dist 7 yesterday", "failed rat in Distrct 7 last week", "delivered orders between 1 and 7 nov",
              "orders over the weekend"):
        assert route(q, TODAY)["kind"] == "clarify", q
    assert route("orders in district yesterday", TODAY)["need"] == "which_district"


def test_negation_and_single_driver_are_not_guessed():
    assert route("how many orders were not delivered yesterday", TODAY)["need"] == "negation"
    assert route("failed rate last week except District 7", TODAY)["need"] == "negation"
    assert route("orders for driver DRV012 last week", TODAY)["need"] == "one_driver"


def test_late_ranking_puts_the_latest_first():
    r = route("which drivers were late the most last week", TODAY)
    assert r["args"]["metric"] == "late" and r["args"]["order"] == "desc"


def test_cancelled_cannot_be_split_by_driver(con):
    with pytest.raises(QueryError):
        metric_breakdown(con, "cancelled", "driver", "2026-11-16", "2026-11-22")


def test_previous_period_is_shifted_not_repeated():
    r = route("orders last 7 days vs previous 7 days", TODAY)["args"]
    assert (r["start_a"], r["start_b"], r["end_b"]) == ("2026-11-20", "2026-11-13", "2026-11-19")
    r = route("on time rate this week compared to the week before", TODAY)["args"]
    assert (r["start_b"], r["end_b"]) == ("2026-11-16", "2026-11-19")


def test_comparison_second_period_and_split():
    r = route("orders last week vs the month before", TODAY)["args"]
    assert (r["start_b"], r["end_b"]) == ("2026-10-16", "2026-10-22")
    r = route("đơn tuần này so với tuần trước nữa", TODAY)["args"]
    assert (r["start_b"], r["end_b"]) == ("2026-11-09", "2026-11-15")
    assert route("failed rate by district this week vs last week", TODAY)["need"] == "compare_split"
    assert route("how many orders were delivered on time last week", TODAY)["need"] == "rate_or_count"
    assert route("orders yesterday and today", TODAY)["reason"] == "today_not_loaded"
    assert route("tỉ lệ đúng giờ tháng này là bao nhiêu", TODAY)["args"]["metric"] == "on_time_rate"
