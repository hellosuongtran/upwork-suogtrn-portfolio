"""Offline brain: turns a question into one call from the catalog, a question back, or a refusal.

It works on a fixed vocabulary in English and Vietnamese (accents optional). Any word or number
it cannot place, a negation, or a filter it does not support gets a question back instead of a
best guess. Wording made only of known words can still be misread; see questions/probes.txt.
"""
import re
import unicodedata
from datetime import date, timedelta

from .catalog import DISTRICTS, METRICS


def norm(text):
    t = unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D"))
    t = "".join(ch for ch in t if unicodedata.category(ch) != "Mn").lower()
    t = t.replace("’", "'")
    t = re.sub(r"(?<=[a-z])-(?=[a-z])", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _rx(*words):
    return re.compile(r"\b(?:" + "|".join(words) + r")\b")


VI_WORDS = _rx("bao nhieu", "hom qua", "hom nay", "tuan", "thang", "quan", "don", "tai xe", "ngay", "so sanh",
               "ty le", "ti le", "nao", "nhat", "giao", "cua", "co")
ORDER_ID = re.compile(r"\bsd[\s\-_]*(\d{6})\b")
DRIVER_ID = re.compile(r"\bdrv\s*\d+\b")
PII = _rx("phone", "phones", "phone numbers?", "so dien thoai", "sdt", "dien thoai", "address", "addresses",
          "dia chi", "email", "cmnd", "cccd", "contact", "lien he", "call the customer", "call the driver",
          "call customer", "call driver", "goi cho", "goi khach", "goi tai xe", "name of the customer",
          "customer name", "ten khach")
FUTURE = _rx("forecast", "predict", "prediction", "next week", "next month", "tomorrow", "will", "du bao",
             "tuan sau", "tuan toi", "thang sau", "thang toi", "ngay mai", "se")
WHY = _rx("why", "tai sao", "vi sao", "nguyen nhan", "cause", "reason")
MONEY = _rx("revenue", "profit", "margin", "price", "prices", "fee", "fees", "doanh thu", "loi nhuan", "gia", "phi")
NEGATION = re.compile(r"\b(?:not|no|except|excluding|exclude|other than|without|isn't|wasn't|weren't|didn't|"
                      r"don't|doesn't|never|ngoai tru|tru|ngoai|chua giao)\b|\bkhong\b(?!\s*[?.!]*\s*$)")
COMPARE = _rx("vs", "versus", "compare", "compared", "comparison", "so sanh", "so voi")
PREVIOUS = re.compile(r"\b(?:the (?:week|day|month) before|previous period|period before|the \d{1,3} days before|"
                      r"previous \d{1,3} days?|ky truoc|truoc do|prior)\b")
HOW_MANY = _rx("how many", "bao nhieu", "number of")
TIME_WORD = _rx("how long", "bao lau", "thoi gian")
LOCATION_WORD = _rx("district", "quan", "khu vuc", "area", "zone", "ward", "phuong")
RANKING = _rx("most", "highest", "max", "top", "least", "lowest", "fewest", "min", "best", "worst", "slowest",
              "fastest", "which", "nhieu nhat", "cao nhat", "lon nhat", "it nhat", "thap nhat", "nho nhat",
              "tot nhat", "te nhat", "kem nhat", "cham nhat", "nhanh nhat", "nao")

RATE_WORD = re.compile(r"\b(?:rate|ratio|ty le|ti le|percent|percentage|phan tram)\b|%")
AVG_WORD = _rx("average", "avg", "mean", "per order", "trung binh", "moi don")
LATE = r"(?:late|tre|tre hen|giao tre|delayed)"

METRIC_WORDS = [  # checked in this order; a specific metric wins over "orders"
    ("failed_rate", re.compile(r"\b(?:fail\w*|that bai|giao hong)\b.*(?:\b(?:rate|ty le|ti le|percent|phan tram)\b|%)"
                               r"|(?:\b(?:rate|ty le|ti le|percent|phan tram)\b|%).*\b(?:fail\w*|that bai|giao hong)\b")),
    ("late_rate", re.compile(r"\b" + LATE + r"\b.*(?:\b(?:rate|ty le|ti le|percent|phan tram)\b|%)"
                             r"|(?:\b(?:rate|ty le|ti le|percent|phan tram)\b|%).*\b" + LATE + r"\b")),
    ("on_time_rate", _rx("on time", "ontime", "dung gio", "dung han")),
    ("late", re.compile(r"\b" + LATE + r"\b")),
    ("avg_delivery_min", _rx("delivery time", "how long", "minutes", "mins", "thoi gian giao", "bao lau", "phut",
                             "slow", "slowest", "fast", "fastest", "nhanh", "cham")),
    ("cod_collected", _rx("cod", "thu ho", "cash")),
    ("cancelled", _rx("cancel", "cancels", "cancelled", "canceled", "cancellations?", "huy")),
    ("failed", _rx(r"fail\w*", "that bai", "giao hong")),
    ("active_drivers", re.compile(r"\bactive (?:drivers?|shippers?)\b|\b(?:how many|number of|bao nhieu|so)"
                                  r" (?:drivers?|shippers?|tai xe)\b|\btai xe (?:hoat dong|active)\b")),
    ("delivered", _rx("delivered", "deliveries", "completed", "complete", "thanh cong", "hoan thanh", "giao duoc",
                      "da giao", "giao nhieu don", "giao it don", "giao nhieu nhat", "giao it nhat")),
    ("orders", _rx("orders?", "volume", "don", "don hang", "san luong")),
]
_JOIN = r"(?:and|va|&|,|plus)"
_ORD = r"(?:total\s+|so\s+)?(?:orders?|don hang|don)"
ORDERS_ALONE = re.compile(r"^\s*(?:how many\s+|bao nhieu\s+)?" + _ORD + r"\s*" + _JOIN + r"\s"
                          r"|\s" + _JOIN + r"\s+" + _ORD + r"\s*(?:$|[?.,]|\b(?:in|on|for|yesterday|last|this|hom|"
                          r"tuan|thang|o|tai|quan)\b)")

DISTRICT_WORDS = {
    "District 1": r"(?:(?:district|quan|q|d)\.?\s*1(?!\d)|(?:district|quan) (?:one|mot))",
    "District 3": r"(?:(?:district|quan|q|d)\.?\s*3(?!\d)|(?:district|quan) (?:three|ba))",
    "District 7": r"(?:(?:district|quan|q|d)\.?\s*7(?!\d)|(?:district|quan) (?:seven|bay))",
    "Binh Thanh": r"binh thanh",
    "Tan Binh": r"tan binh",
    "Thu Duc": r"thu duc",
}
ANY_DISTRICT = re.compile(r"\b(?:district|quan|q|d)\.?\s*(\d{1,2})\b")

GROUP_DISTRICT = _rx("by district", "per district", "each district", "every district", "which district",
                     "across districts", "districts", "theo quan", "tung quan", "moi quan", "cac quan", "quan nao",
                     "khu vuc nao")
GROUP_DAY = _rx("by day", "per day", "daily", "each day", "every day", "which day", "day by day", "theo ngay",
                "tung ngay", "moi ngay", "ngay nao", "hang ngay")
GROUP_DRIVER = _rx("drivers?", "shippers?", "tai xe")
DESC = _rx("most", "highest", "max", "top", "nhieu nhat", "cao nhat", "lon nhat")
ASC = _rx("least", "lowest", "fewest", "min", "it nhat", "thap nhat", "nho nhat")
BEST = _rx("best", "tot nhat", "fastest", "nhanh nhat")
WORST = _rx("worst", "te nhat", "kem nhat", "toi nhat", "slowest", "cham nhat")
TOP_N = re.compile(r"\btop\s*(\d{1,2})\b|\b(\d{1,2})\s*(?:drivers|shippers?|tai xe)\b")

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
FULL = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
        "november", "december"]
MON = r"(" + "|".join(FULL + MONTHS + ["sept"]) + r")"
MONTH_NAME = re.compile(r"\b" + MON + r"(?:\s+(\d{4}))?\b")
MONTH_VI = re.compile(r"\bthang\s*(\d{1,2})(?:\s*(?:/|nam)\s*(\d{4}))?\b")
ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
DMY = re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}))?\b")
DAY_MON = re.compile(r"\b(\d{1,2})\s+" + MON + r"\b|\b" + MON + r"\s+(\d{1,2})\b(?!\s*\d)")
LAST_N = re.compile(r"\b(?:last|past|previous)\s+(\d{1,3})\s+days?\b|\b(\d{1,3})\s+ngay\s+(?:qua|gan day|gan nhat|vua qua)\b")
RANGE_JOIN = re.compile(r"^\s*(?:to|until|through|till|and|-|–|den|toi|va)\s*$")

# Every word the router may read without understanding it in a pattern above: filler, question
# words, and the pieces of the patterns. Anything else in a question makes it ask back.
VOCAB = set("""
what whats s is are was were be been the a an of in on for at by to from and or vs versus how many much did do does
we our us i my me you your get got have had has give show tell please which who total number numbers count all each
every per there it its with this that last past previous so far between until through till compared compare
comparison rate ratio percent percentage average avg mean top most least highest lowest best worst max min fewest
status order orders day days daily week weeks month months by district districts city whole overall like can could
any some about yesterday today what's the were list breakdown split across over across value values were here
delivered deliveries delivery completed complete failed fail failure failures failing cancelled canceled cancel
cancels cancellation cancellations on time ontime late delayed minutes mins long slow slowest fast fastest cod cash
collected collection active drivers driver shippers shipper volume rank ranking ranked during did we happen happened
had went go see check need want know much one when
co bao nhieu la cua o tai trong theo tung moi cac nao nhat hom qua nay tuan truoc thang ngay so voi sanh don hang
giao thanh cong that bai huy ty ti le dung gio han tre hen thoi gian trung binh phut thu ho tien xe hoat dong quan
khu vuc chua roi duoc da bi gan day vua tu den toi va nhieu it cao thap lon nho tot te kem cham nhanh toan pho
nua do ky the nhu nhe vay a oi minh cho xem bang hong lam mat bao lau san luong khong
""".split())


def _month(year, m, today):
    if date(year, m, 1) > today:
        year -= 1
    first = date(year, m, 1)
    nxt = date(year + (m == 12), m % 12 + 1, 1)
    return first, nxt - timedelta(days=1)


def _month_back(d):
    first = (d.replace(day=1) - timedelta(days=1)).replace(day=1)
    last = d.replace(day=1) - timedelta(days=1)
    return first.replace(day=min(d.day, last.day))


def find_periods(t, today):
    """Periods named in the text, in reading order, and the character spans they used."""
    y = today - timedelta(days=1)
    monday = today - timedelta(days=today.weekday())
    found = []

    def add(m, s, e, label):
        found.append((m.start(), m.end(), s, e, label))

    for m in _rx("today", "hom nay").finditer(t):
        add(m, today, today, "today")
    for m in _rx("yesterday", "hom qua").finditer(t):
        add(m, y, y, "yesterday")
    for m in _rx("day before yesterday", "hom kia").finditer(t):
        add(m, today - timedelta(days=2), today - timedelta(days=2), "day before yesterday")
    for m in LAST_N.finditer(t):
        n = int(m.group(1) or m.group(2))
        if n >= 1:
            add(m, today - timedelta(days=n), y, f"last {n} days")
    for m in _rx("this week", "tuan nay").finditer(t):
        add(m, monday, y, "this week")
    for m in _rx("last week", "previous week", "tuan truoc", "tuan roi").finditer(t):
        add(m, monday - timedelta(days=7), monday - timedelta(days=1), "last week")
    for m in _rx("the week before last", "week before last", "tuan truoc nua").finditer(t):
        add(m, monday - timedelta(days=14), monday - timedelta(days=8), "week before last")
    for m in _rx("the month before last", "month before last", "thang truoc nua").finditer(t):
        first = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
        first = (first - timedelta(days=1)).replace(day=1)
        add(m, *_month(first.year, first.month, today), "month before last")
    for m in _rx("this month", "thang nay", "so far this month").finditer(t):
        add(m, today.replace(day=1), y, "this month")
    for m in _rx("last month", "previous month", "thang truoc", "thang roi").finditer(t):
        first = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
        add(m, *_month(first.year, first.month, today), "last month")
    for m in MONTH_NAME.finditer(t):
        if not m.group(2) and (re.match(r"\s*\d{1,2}\b", t[m.end():]) or re.search(r"\b\d{1,2}\s*$", t[:m.start()])):
            continue  # "Nov 15" / "15 Nov" is a day, handled below
        if m.group(1) == "may" and not re.search(r"\b(?:in|of|during)\s+$", t[:m.start()]):
            continue
        mon = MONTHS.index(m.group(1)[:3]) + 1
        if m.group(2):
            year = int(m.group(2))
            s, e = date(year, mon, 1), _month(year, mon, date(year, 12, 31))[1]
        else:
            s, e = _month(today.year, mon, today)
        add(m, s, min(e, y), m.group(0))
    for m in MONTH_VI.finditer(t):
        mon = int(m.group(1))
        if 1 <= mon <= 12:
            if m.group(2):
                year = int(m.group(2))
                s, e = date(year, mon, 1), _month(year, mon, date(year, 12, 31))[1]
            else:
                s, e = _month(today.year, mon, today)
            add(m, s, min(e, y), f"thang {mon}")
    for m in ISO.finditer(t):
        try:
            d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            continue
        add(m, d, d, d.isoformat())
    for m in DMY.finditer(t):
        try:
            d = date(int(m.group(3) or today.year), int(m.group(2)), int(m.group(1)))
        except ValueError:
            continue
        add(m, d, d, d.isoformat())
    for m in DAY_MON.finditer(t):
        day, mon = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
        try:
            d = date(today.year, MONTHS.index(mon[:3]) + 1, int(day))
        except ValueError:
            continue
        add(m, d, d, d.isoformat())

    found.sort()
    kept = []  # drop a match inside a longer one ("day before yesterday" contains "yesterday")
    for f in found:
        if any(k[0] <= f[0] and f[1] <= k[1] and (k[1] - k[0]) > (f[1] - f[0]) for k in found):
            continue
        kept.append(f)
    merged = []  # "from 10/11 to 15/11" is one period
    for f in kept:
        if (merged and RANGE_JOIN.match(t[merged[-1][1]:f[0]]) and merged[-1][2] == merged[-1][3] and f[2] == f[3]
                and "today" not in (merged[-1][4], f[4])):
            p = merged[-1]
            merged[-1] = (p[0], f[1], p[2], f[3], f"{p[2].isoformat()} to {f[3].isoformat()}")
        else:
            merged.append(f)
    return [(s, e, label) for _, _, s, e, label in merged], [(a, b) for a, b, *_ in merged]


def find_metrics(t):
    hits = [name for name, rx in METRIC_WORDS if rx.search(t)]
    if "failed_rate" in hits:
        hits = [h for h in hits if h != "failed"]
    if "late_rate" in hits:
        hits = [h for h in hits if h != "late"]
    if "delivered" in hits and len([h for h in hits if h != "orders"]) > 1:
        hits = [h for h in hits if h != "delivered"]  # "failed deliveries", "late deliveries"
    specific = [h for h in hits if h != "orders"]
    if specific and ORDERS_ALONE.search(t):
        return ["orders"] + specific  # "orders and failed deliveries" names two numbers
    return specific or hits


def find_districts(t):
    named, spans = [], []
    for d, rx in DISTRICT_WORDS.items():
        for m in re.finditer(r"\b" + rx + r"\b", t):
            if d not in named:
                named.append(d)
            spans.append(m.span())
    unknown = [m.group(0) for m in ANY_DISTRICT.finditer(t) if m.group(1) not in ("1", "3", "7")]
    return named, unknown, spans


def unknown_words(t, spans):
    rest = list(t)
    for a, b in spans:
        rest[a:b] = " " * (b - a)
    tokens = re.findall(r"[a-z]+|\d+", "".join(rest))
    return [w for w in tokens if w not in VOCAB]


def detect_lang(question, t):
    if any(ord(ch) > 127 for ch in question.replace("’", "'").replace("–", "-")):
        return "vi"
    return "vi" if len(VI_WORDS.findall(t)) >= 2 else "en"


def route(question, today):
    """Return {"kind": "call"|"clarify"|"refuse", ...} for one question."""
    t = norm(question)
    out = {"lang": detect_lang(question, t)}

    def refuse(reason):
        return {**out, "kind": "refuse", "reason": reason}

    def clarify(need, **extra):
        return {**out, "kind": "clarify", "need": need, **extra}

    if PII.search(t):
        return refuse("private")
    m = ORDER_ID.search(t)
    if m:
        return {**out, "kind": "call", "tool": "order_status", "args": {"order_id": f"SD{m.group(1)}"}}
    if FUTURE.search(t):
        return refuse("future")
    if WHY.search(t):
        return refuse("why")
    if MONEY.search(t):
        return refuse("not_in_data")
    if DRIVER_ID.search(t):
        return clarify("one_driver")
    if NEGATION.search(t):
        return clarify("negation")

    districts, unknown_d, d_spans = find_districts(t)
    metrics = find_metrics(t)
    periods, p_spans = find_periods(t, today)
    if unknown_d:
        return refuse("unknown_district")
    extra = [m.span() for rx in (TOP_N, PREVIOUS) for m in rx.finditer(t)]
    unknown = unknown_words(t, p_spans + d_spans + extra)
    if not metrics:
        if unknown and not (periods or districts):
            return refuse("out_of_scope")
        return clarify("metric")
    if unknown:
        return clarify("unknown_word", word=unknown[0])
    if len(metrics) > 1:
        return clarify("one_metric")
    if len(districts) > 1:
        return clarify("one_district")
    metric = metrics[0]
    if RATE_WORD.search(t) and METRICS[metric][2] != "rate":
        return clarify("rate_unknown")
    if AVG_WORD.search(t) and metric != "avg_delivery_min":
        return clarify("rate_unknown")
    if (HOW_MANY.search(t) and METRICS[metric][2] in ("rate", "minutes") and not TIME_WORD.search(t)
            and not RATE_WORD.search(t) and not AVG_WORD.search(t)):
        return clarify("rate_or_count")  # "how many delivered on time" asks for a count we do not have
    if any(label == "today" or e >= today for _, e, label in periods):
        return refuse("today_not_loaded")
    if not periods:
        return clarify("period")

    district = districts[0] if districts else None
    if not district and LOCATION_WORD.search(t) and not (GROUP_DISTRICT.search(t) or RANKING.search(t)):
        return clarify("which_district")  # a place word without a place: never fall back to the whole city
    if COMPARE.search(t):
        if GROUP_DISTRICT.search(t) or GROUP_DAY.search(t) or RANKING.search(t) or (
                GROUP_DRIVER.search(t) and metric != "active_drivers"):
            return clarify("compare_split")  # a comparison is one line; it cannot also split or rank
        if len(periods) == 1 and PREVIOUS.search(t):
            periods.append(periods[0])
        if len(periods) >= 2 and periods[0][:2] == periods[1][:2]:
            prev = PREVIOUS.search(t)
            if not prev:
                return clarify("second_period")
            s0, e0, _ = periods[0]
            word = prev.group(0)
            near = word if re.search(r"week|month|day", word) else t[max(0, prev.start() - 12):prev.end()]
            if "week" in near or "tuan" in near:
                periods[1] = (s0 - timedelta(days=7), e0 - timedelta(days=7), "week before")  # same weekdays
            elif "month" in near or "thang" in near:
                periods[1] = (_month_back(s0), _month_back(e0), "month before")
            else:
                n = (e0 - s0).days + 1
                periods[1] = (s0 - timedelta(days=n), e0 - timedelta(days=n), "period before")
        if len(periods) < 2:
            return clarify("second_period")
        (sa, ea, _), (sb, eb, _) = periods[:2]
        args = {"metric": metric, "start_a": sa.isoformat(), "end_a": ea.isoformat(),
                "start_b": sb.isoformat(), "end_b": eb.isoformat()}
        if district:
            args["district"] = district
        return {**out, "kind": "call", "tool": "compare_periods", "args": args}
    if len(periods) > 1:
        return clarify("one_period")

    start, end, _ = periods[0]
    args = {"metric": metric, "start": start.isoformat(), "end": end.isoformat()}
    if district:
        args["district"] = district

    group = None
    if GROUP_DISTRICT.search(t) or (not district and LOCATION_WORD.search(t) and RANKING.search(t)):
        group = "district"  # "the slowest district", "district with the most late deliveries"
    elif GROUP_DAY.search(t):
        group = "day"
    elif GROUP_DRIVER.search(t) and metric != "active_drivers":
        group = "driver"
    if group is None:
        return {**out, "kind": "call", "tool": "metric_total", "args": args}

    better = METRICS[metric][3]
    if BEST.search(t) or WORST.search(t):
        want_high = bool(BEST.search(t)) == (better is not False)
        order = "desc" if want_high else "asc"
    elif ASC.search(t):
        order = "asc"
    elif DESC.search(t) or group != "day":
        order = "desc"
    else:
        order = "key"
    args.update({"group_by": group, "order": order})
    if group == "driver":
        n = TOP_N.search(t)
        args["top_n"] = int(n.group(1) or n.group(2)) if n else 5
    return {**out, "kind": "call", "tool": "metric_breakdown", "args": args}
