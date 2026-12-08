"""The only queries the assistant can run.

Each query builds its SQL from whitelisted pieces and binds every value as a parameter, so
no question, from a person or from a model, can turn into free SQL. None of them selects a
phone number, and the database is opened read-only.
"""
import sqlite3
from datetime import date

DISTRICTS = ["District 1", "District 3", "District 7", "Binh Thanh", "Tan Binh", "Thu Duc"]

# name: SQL for the value, SQL for its base (rows the value is computed over), kind,
#       whether higher is better (None when neither), short definition
METRICS = {
    "orders": ("COUNT(*)", "COUNT(*)", "count", None, "orders created, any status"),
    "delivered": ("SUM(status = 'delivered')", "COUNT(*)", "count", True, "orders delivered"),
    "failed": ("SUM(status = 'failed')", "COUNT(*)", "count", False, "delivery attempts that failed"),
    "cancelled": ("SUM(status = 'cancelled')", "COUNT(*)", "count", False, "orders cancelled before pickup"),
    "failed_rate": ("1.0 * SUM(status = 'failed') / NULLIF(SUM(status IN ('delivered', 'failed')), 0)",
                    "SUM(status IN ('delivered', 'failed'))", "rate", False,
                    "failed / (delivered + failed); cancelled orders are not counted"),
    "on_time_rate": ("1.0 * SUM(status = 'delivered' AND on_time = 1) / NULLIF(SUM(status = 'delivered'), 0)",
                     "SUM(status = 'delivered')", "rate", True, "delivered within 60 minutes / delivered"),
    "late": ("SUM(status = 'delivered' AND on_time = 0)", "SUM(status = 'delivered')", "count", False,
             "delivered after more than 60 minutes"),
    "late_rate": ("1.0 * SUM(status = 'delivered' AND on_time = 0) / NULLIF(SUM(status = 'delivered'), 0)",
                  "SUM(status = 'delivered')", "rate", False, "delivered after more than 60 minutes / delivered"),
    "avg_delivery_min": ("AVG(CASE WHEN status = 'delivered' THEN delivery_min END)",
                         "SUM(status = 'delivered')", "minutes", False, "average minutes, delivered orders only"),
    "cod_collected": ("SUM(CASE WHEN status = 'delivered' THEN cod_vnd ELSE 0 END)",
                      "SUM(status = 'delivered')", "vnd", None, "cash on delivery collected on delivered orders"),
    "active_drivers": ("COUNT(DISTINCT CASE WHEN status = 'delivered' THEN driver_id END)",
                       "COUNT(*)", "count", None, "drivers with at least one delivery"),
}
GROUPS = {"district": "district", "day": "created_date", "driver": "driver_id"}
MIN_DRIVER_BASE = 20  # a driver needs this many orders behind a rate before being ranked on it
MAX_TOP = 20


class QueryError(ValueError):
    """A request the catalog refuses: unknown metric, bad dates, no data."""


def connect(path):
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def data_range(con):
    lo, hi = con.execute("SELECT MIN(created_date), MAX(created_date) FROM orders").fetchone()
    return date.fromisoformat(lo), date.fromisoformat(hi)


def _window(con, start, end):
    try:
        s, e = date.fromisoformat(start), date.fromisoformat(end)
    except (TypeError, ValueError):
        raise QueryError(f"dates must be YYYY-MM-DD, got {start!r} and {end!r}")
    if s > e:
        raise QueryError(f"start {s} is after end {e}")
    lo, hi = data_range(con)
    if e < lo or s > hi:
        raise QueryError(f"no data for {s} to {e}; the data covers {lo} to {hi}")
    return max(s, lo).isoformat(), min(e, hi).isoformat()


def _metric(metric):
    if metric not in METRICS:
        raise QueryError(f"unknown metric {metric!r}; known: {', '.join(METRICS)}")
    return METRICS[metric]


def _where(start, end, district):
    if district is not None and district not in DISTRICTS:
        raise QueryError(f"unknown district {district!r}; known: {', '.join(DISTRICTS)}")
    where, params = "created_date BETWEEN ? AND ?", [start, end]
    if district is not None:
        where += " AND district = ?"
        params.append(district)
    return where, params


def metric_total(con, metric, start, end, district=None):
    value_sql, base_sql, *_ = _metric(metric)
    s, e = _window(con, start, end)
    where, params = _where(s, e, district)
    sql = f"SELECT {value_sql}, {base_sql} FROM orders WHERE {where}"
    value, base = con.execute(sql, params).fetchone()
    return {"value": value, "base": base, "start": s, "end": e, "sql": sql, "params": params,
            "clipped": (s, e) != (start, end)}


def metric_breakdown(con, metric, group_by, start, end, district=None, top_n=None, order="desc"):
    value_sql, base_sql, kind, *_ = _metric(metric)
    if group_by not in GROUPS:
        raise QueryError(f"group_by must be one of {', '.join(GROUPS)}")
    if order not in ("desc", "asc", "key"):
        raise QueryError("order must be desc, asc or key")
    if top_n is not None and not (isinstance(top_n, int) and 1 <= top_n <= MAX_TOP):
        raise QueryError(f"top_n must be 1 to {MAX_TOP}")
    if group_by == "driver" and metric == "cancelled":
        raise QueryError("cancelled orders are cancelled before a driver is assigned, so they cannot be split by driver")
    key = GROUPS[group_by]
    s, e = _window(con, start, end)
    where, params = _where(s, e, district)
    if group_by == "driver":
        where += " AND driver_id IS NOT NULL"
    min_base = MIN_DRIVER_BASE if group_by == "driver" and kind in ("rate", "minutes") else 1
    sort = {"desc": "value DESC", "asc": "value ASC", "key": "key ASC"}[order]
    sql = (f"SELECT {key} AS key, {value_sql} AS value, {base_sql} AS base FROM orders WHERE {where} "
           f"GROUP BY {key} HAVING base >= ? ORDER BY {sort}, key ASC")
    params = params + [min_base]
    if top_n:
        sql += " LIMIT ?"
        params.append(top_n)
    rows = [{"key": k, "value": v, "base": b} for k, v, b in con.execute(sql, params)]
    return {"rows": rows, "start": s, "end": e, "min_base": min_base, "sql": sql, "params": params,
            "clipped": (s, e) != (start, end)}


def compare_periods(con, metric, start_a, end_a, start_b, end_b, district=None):
    a = metric_total(con, metric, start_a, end_a, district)
    b = metric_total(con, metric, start_b, end_b, district)
    kind = METRICS[metric][2]
    days_a = (date.fromisoformat(a["end"]) - date.fromisoformat(a["start"])).days + 1
    days_b = (date.fromisoformat(b["end"]) - date.fromisoformat(b["start"])).days + 1
    out = {"a": a, "b": b, "days_a": days_a, "days_b": days_b, "sql": a["sql"]}
    if days_a != days_b and metric == "active_drivers":
        out["not_comparable"] = "active drivers over periods of different length cannot be compared"
    elif days_a != days_b and kind in ("count", "vnd") and a["value"] is not None and b["value"] is not None:
        out["per_day"] = {"a": a["value"] / days_a, "b": b["value"] / days_b}
    return out


def order_status(con, order_id):
    oid = "".join(ch for ch in str(order_id).upper() if ch.isalnum())
    sql = ("SELECT order_id, created_date, district, status, on_time, delivery_min "
           "FROM orders WHERE order_id = ?")
    row = con.execute(sql, [oid]).fetchone()
    found = dict(zip(("order_id", "created_date", "district", "status", "on_time", "delivery_min"), row)) if row else None
    return {"order_id": oid, "order": found, "sql": sql, "params": [oid]}


TOOLS = {
    "metric_total": metric_total,
    "metric_breakdown": metric_breakdown,
    "compare_periods": compare_periods,
    "order_status": order_status,
}


def run(con, tool, args):
    if tool not in TOOLS:
        raise QueryError(f"unknown query {tool!r}")
    try:
        return TOOLS[tool](con, **args)
    except TypeError as e:
        raise QueryError(f"bad arguments for {tool}: {e}")


_period = {"type": "string", "description": "YYYY-MM-DD"}
_metric_s = {"type": "string", "enum": list(METRICS),
             "description": "; ".join(f"{k}: {v[4]}" for k, v in METRICS.items())}
_district = {"type": "string", "enum": DISTRICTS, "description": "omit for the whole city"}

# The same catalog described for a model that calls tools (see claude_agent.py).
TOOL_SCHEMAS = [
    {"name": "metric_total", "description": "One number for a metric over a date range, city-wide or for one district.",
     "input_schema": {"type": "object", "properties": {"metric": _metric_s, "start": _period, "end": _period,
                                                         "district": _district},
                      "required": ["metric", "start", "end"], "additionalProperties": False}},
    {"name": "metric_breakdown", "description": "A metric split by district, by day or by driver, sorted.",
     "input_schema": {"type": "object", "properties": {
         "metric": _metric_s, "group_by": {"type": "string", "enum": list(GROUPS)}, "start": _period, "end": _period,
         "district": _district, "top_n": {"type": "integer", "minimum": 1, "maximum": MAX_TOP},
         "order": {"type": "string", "enum": ["desc", "asc", "key"], "description": "key = chronological / by name"}},
         "required": ["metric", "group_by", "start", "end"], "additionalProperties": False}},
    {"name": "compare_periods", "description": "The same metric over two date ranges.",
     "input_schema": {"type": "object", "properties": {"metric": _metric_s, "start_a": _period, "end_a": _period,
                                                         "start_b": _period, "end_b": _period, "district": _district},
                      "required": ["metric", "start_a", "end_a", "start_b", "end_b"], "additionalProperties": False}},
    {"name": "order_status", "description": "Status of one order by id (SD followed by 6 digits). No contact details.",
     "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"}},
                      "required": ["order_id"], "additionalProperties": False}},
]
