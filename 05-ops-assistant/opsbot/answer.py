"""Turn a routed question and its query result into a short reply, in the asker's language.

Every reply that carries a number ends with the query that produced it and how far the data goes.
"""
from datetime import date

from .catalog import METRICS, QueryError, data_range, run

LABEL = {
    "en": {"orders": "orders", "delivered": "delivered", "failed": "failed deliveries", "cancelled": "cancelled",
           "failed_rate": "failed rate", "on_time_rate": "on-time rate", "late": "late deliveries",
           "late_rate": "late rate", "avg_delivery_min": "average delivery time",
           "cod_collected": "COD collected", "active_drivers": "active drivers"},
    "vi": {"orders": "đơn", "delivered": "đơn giao thành công", "failed": "đơn giao thất bại", "cancelled": "đơn hủy",
           "failed_rate": "tỉ lệ giao thất bại", "on_time_rate": "tỉ lệ đúng giờ", "late": "đơn giao trễ",
           "late_rate": "tỉ lệ giao trễ",
           "avg_delivery_min": "thời gian giao trung bình", "cod_collected": "tiền thu hộ (COD)",
           "active_drivers": "tài xế hoạt động"},
}
DISTRICT_VI = {"District 1": "Quận 1", "District 3": "Quận 3", "District 7": "Quận 7", "Binh Thanh": "Bình Thạnh",
               "Tan Binh": "Tân Bình", "Thu Duc": "Thủ Đức"}

TEXT = {
    "private": {"en": "I can't share phone numbers, addresses or other contact details. Ask the support lead "
                      "if you need to reach a customer or a driver.",
                "vi": "Mình không chia sẻ số điện thoại, địa chỉ hay thông tin liên hệ. Cần liên hệ khách hoặc "
                      "tài xế thì hỏi trưởng nhóm CS nhé."},
    "future": {"en": "I only report what already happened; I don't forecast.",
               "vi": "Mình chỉ báo số đã xảy ra, không dự báo."},
    "why": {"en": "I can show the numbers, not the cause. Try: \"failed deliveries by day in District 7 last 7 days\".",
            "vi": "Mình chỉ đưa số, không kết luận nguyên nhân. Thử hỏi: \"đơn thất bại theo ngày quận 7 7 ngày qua\"."},
    "not_in_data": {"en": "Revenue, prices and fees are not in the data I can read.",
                    "vi": "Doanh thu, giá và phí không nằm trong dữ liệu mình được đọc."},
    "unknown_district": {"en": "Swiftdrop serves six districts: {d}.", "vi": "Swiftdrop chỉ phục vụ 6 khu vực: {d}."},
    "out_of_scope": {"en": "I answer questions about orders, deliveries, COD and drivers. For example: \"failed rate in "
                           "District 7 last week\".",
                     "vi": "Mình trả lời về đơn, giao hàng, COD và tài xế. Ví dụ: \"tỉ lệ giao thất bại quận 7 tuần trước\"."},
    "today_not_loaded": {"en": "Today's data is not loaded yet; the data runs through {end}.",
                         "vi": "Dữ liệu hôm nay chưa về; dữ liệu mới đến hết ngày {end}."},
    "metric": {"en": "Which number? Orders, delivered, failed, cancelled, failed rate, on-time rate, delivery time, "
                     "COD or active drivers.",
               "vi": "Bạn cần số nào? Đơn, giao thành công, thất bại, hủy, tỉ lệ thất bại, tỉ lệ đúng giờ, thời gian "
                     "giao, COD hay số tài xế hoạt động."},
    "one_metric": {"en": "One number at a time, please: which one first?",
                   "vi": "Mỗi lần một số thôi nhé: bạn muốn xem số nào trước?"},
    "one_district": {"en": "One district at a time, or ask \"by district\" to see all of them.",
                     "vi": "Mỗi lần một quận, hoặc hỏi \"theo quận\" để xem tất cả."},
    "period": {"en": "For which period? For example yesterday, last week, this month or 15/11.",
               "vi": "Cho khoảng thời gian nào? Ví dụ hôm qua, tuần trước, tháng này hoặc 15/11."},
    "second_period": {"en": "Compared with which period? Name both, e.g. \"this week vs last week\".",
                      "vi": "So với khoảng nào? Nêu cả hai, ví dụ \"tuần này so với tuần trước\"."},
    "which_district": {"en": "Which district? Swiftdrop serves {d}.", "vi": "Khu vực nào? Swiftdrop phục vụ {d}."},
    "rate_unknown": {"en": "The rates I have are failed rate, on-time rate and late rate, and the only average is "
                           "delivery time. For anything else I can give the count, e.g. \"cancelled orders this week\".",
                     "vi": "Mình có tỉ lệ giao thất bại, tỉ lệ đúng giờ, tỉ lệ giao trễ, và chỉ có trung bình thời gian "
                           "giao. Số khác thì mình đưa số lượng, ví dụ \"đơn hủy tuần này\"."},
    "unknown_word": {"en": "I didn't understand \"{word}\". Could you rephrase? For example: \"failed rate in District 7 "
                           "last week\".",
                     "vi": "Mình chưa hiểu \"{word}\". Bạn hỏi lại giúp mình nhé, ví dụ: \"tỉ lệ giao thất bại quận 7 "
                           "tuần trước\"."},
    "negation": {"en": "I can't exclude or negate yet. Ask for what you want directly, e.g. \"failed deliveries\" "
                       "instead of \"not delivered\", or \"by district\" to see every district.",
                 "vi": "Mình chưa xử lý được câu phủ định hay loại trừ. Hỏi thẳng số cần xem, ví dụ \"đơn giao thất bại\", "
                       "hoặc \"theo quận\" để xem từng quận."},
    "compare_split": {"en": "A comparison gives one line. Ask it per district (e.g. \"failed rate in District 7 this week "
                            "vs last week\"), or ask the split for one period.",
                      "vi": "So sánh chỉ ra một dòng. Hỏi từng quận (ví dụ \"tỉ lệ thất bại quận 7 tuần này so với tuần "
                            "trước\"), hoặc hỏi chia theo quận cho một khoảng thời gian."},
    "rate_or_count": {"en": "I have that as a rate or an average, not a count. Counts I have: orders, delivered, failed, "
                            "cancelled, late. Which one do you want?",
                      "vi": "Số này mình chỉ có dạng tỉ lệ hoặc trung bình, không có số lượng. Số lượng mình có: đơn, "
                            "giao thành công, thất bại, hủy, giao trễ. Bạn cần số nào?"},
    "one_driver": {"en": "I can't look up one driver yet. I can rank drivers, e.g. \"top 10 drivers by deliveries last week\".",
                   "vi": "Mình chưa tra được từng tài xế. Mình có thể xếp hạng, ví dụ \"top 10 tài xế giao nhiều đơn nhất tuần trước\"."},
    "one_period": {"en": "One period at a time, or say \"compare\" to put two side by side.",
                   "vi": "Mỗi lần một khoảng thời gian, hoặc nói \"so sánh\" để đặt hai khoảng cạnh nhau."},
}


def fmt(value, metric, lang):
    if value is None:
        return "–"
    kind = METRICS[metric][2]
    sep = "." if lang == "vi" else ","
    if kind == "rate":
        s = f"{100 * value:.1f}%"
        return s.replace(".", ",") if lang == "vi" else s
    if kind == "minutes":
        s = f"{value:.1f}"
        return (s.replace(".", ",") + " phút") if lang == "vi" else s + " min"
    s = f"{int(round(value)):,}".replace(",", sep)
    return s + " VND" if kind == "vnd" else s


def span(s, e, lang):
    s, e = date.fromisoformat(s), date.fromisoformat(e)
    one = (lambda d: f"{d.day}/{d.month}/{d.year}") if lang == "vi" else (lambda d: d.strftime("%-d %b %Y"))
    if s == e:
        return one(s)
    short = (lambda d: f"{d.day}/{d.month}") if lang == "vi" else (lambda d: d.strftime("%-d %b"))
    return f"{short(s)}–{one(e)}"


def where(district, lang):
    if district is None:
        return "toàn thành phố" if lang == "vi" else "whole city"
    return DISTRICT_VI.get(district, district) if lang == "vi" else district


def footer(tool, args, through, lang):
    shown = ", ".join(f"{k}={v}" for k, v in args.items())
    return (f"— truy vấn: {tool}({shown}) · dữ liệu đến hết {through}" if lang == "vi"
            else f"— query: {tool}({shown}) · data through {through}")


def _base_note(metric, base, lang):
    kind = METRICS[metric][2]
    if kind not in ("rate", "minutes") or base is None:
        return ""
    n = f"{base:,}".replace(",", "." if lang == "vi" else ",")
    what = ("delivered + failed", "đơn đã giao hoặc thất bại") if metric == "failed_rate" else ("delivered orders", "đơn đã giao")
    return f" (trên {n} {what[1]})" if lang == "vi" else f" (over {n} {what[0]})"


def reply(con, routed):
    lang = routed["lang"]
    lo, hi = data_range(con)
    if routed["kind"] in ("refuse", "clarify"):
        key = routed.get("reason") or routed.get("need")
        return TEXT[key][lang].format(end=hi.isoformat(), d=", ".join(LABEL_D(lang)), word=routed.get("word", ""))
    tool, args = routed["tool"], routed["args"]
    try:
        res = run(con, tool, args)
    except QueryError as e:
        return (f"Mình không chạy được truy vấn này: {e}." if lang == "vi" else f"I can't run that: {e}.")
    foot = footer(tool, args, hi.isoformat(), lang)
    if tool == "order_status":
        o = res["order"]
        if o is None:
            return (f"Không tìm thấy đơn {res['order_id']}." if lang == "vi" else f"No order {res['order_id']} found.") + "\n" + foot
        st = {"vi": {"delivered": "đã giao", "failed": "giao thất bại", "cancelled": "đã hủy"}}.get(lang, {}).get(o["status"], o["status"])
        extra = ""
        if o["status"] == "delivered":
            late = "đúng giờ" if o["on_time"] else "trễ"
            extra = (f", {o['delivery_min']:.0f} phút, {late}" if lang == "vi"
                     else f", {o['delivery_min']:.0f} min, {'on time' if o['on_time'] else 'late'}")
        line = (f"Đơn {o['order_id']} ({where(o['district'], lang)}, tạo {o['created_date']}): {st}{extra}." if lang == "vi"
                else f"Order {o['order_id']} ({o['district']}, created {o['created_date']}): {st}{extra}.")
        return line + "\n" + foot

    metric = args["metric"]
    name = LABEL[lang][metric]
    district = args.get("district")
    if tool == "metric_total":
        v = fmt(res["value"], metric, lang)
        line = f"{where(district, lang)}, {span(res['start'], res['end'], lang)}: {name} {v}{_base_note(metric, res['base'], lang)}."
        return (_clamp_note(res, lang) if res["clipped"] else "") + line[0].upper() + line[1:] + "\n" + foot

    if tool == "compare_periods":
        a, b = res["a"], res["b"]
        va, vb = a["value"], b["value"]
        kind = METRICS[metric][2]
        def side(r):
            note = _base_note(metric, r["base"], lang).strip()[1:-1]
            return f"{fmt(r['value'], metric, lang)} ({span(r['start'], r['end'], lang)}{', ' + note if note else ''})"
        line = (f"{name[0].upper() + name[1:]}, {where(district, lang)}: {side(a)} "
                + ("so với" if lang == "vi" else "vs") + f" {side(b)}")
        if va is not None and vb is not None and "per_day" not in res and "not_comparable" not in res:
            if kind == "rate":
                line += f", {round(100 * va, 1) - round(100 * vb, 1):+.1f} " + ("điểm %" if lang == "vi" else "pts")
            elif kind == "minutes":
                line += f", {round(va, 1) - round(vb, 1):+.1f} " + ("phút" if lang == "vi" else "min")
            elif vb:
                line += f", {100 * (va - vb) / vb:+.0f}%"
        line += "."
        da, db = res["days_a"], res["days_b"]
        if "per_day" in res:
            pa, pb = res["per_day"]["a"], res["per_day"]["b"]
            change = f", {100 * (pa - pb) / pb:+.0f}%" if pb else ""
            line += (f"\nHai khoảng dài khác nhau ({da} và {db} ngày); tính theo ngày: {fmt(pa, metric, lang)} so với "
                     f"{fmt(pb, metric, lang)}{change}." if lang == "vi" else
                     f"\nThe periods differ in length ({da} vs {db} days); per day: {fmt(pa, metric, lang)} vs "
                     f"{fmt(pb, metric, lang)}{change}.")
        if "not_comparable" in res:
            line += (f"\nHai khoảng dài khác nhau ({da} và {db} ngày) nên số tài xế hoạt động không so sánh được."
                     if lang == "vi" else
                     f"\nThe periods differ in length ({da} vs {db} days), so active drivers are not comparable.")
        clip = [r for r in (a, b) if r["clipped"]]
        return "".join(_clamp_note(r, lang) for r in clip) + line + "\n" + foot

    rows = res["rows"]
    group = args["group_by"]
    head = f"{name[0].upper() + name[1:]} " + (
        {"district": "theo quận", "day": "theo ngày", "driver": "theo tài xế"}[group] if lang == "vi"
        else {"district": "by district", "day": "by day", "driver": "by driver"}[group])
    if group != "district" or district:
        head += f", {where(district, lang)}"
    head += f", {span(res['start'], res['end'], lang)}:"
    if res["clipped"]:
        head = _clamp_note(res, lang) + head
    if not rows:
        return head + (" không có dòng nào." if lang == "vi" else " no rows.") + "\n" + foot
    lines = [head]
    for i, r in enumerate(rows[:12], 1):
        key = where(r["key"], lang) if group == "district" else r["key"]
        mark = "•" if args.get("order") == "key" else f"{i}."
        lines.append(f"{mark} {key}: {fmt(r['value'], metric, lang)}{_base_note(metric, r['base'], lang)}")
    if len(rows) > 12:
        lines.append(f"… +{len(rows) - 12}")
    if res["min_base"] > 1:
        lines.append(f"Chỉ xếp tài xế có từ {res['min_base']} đơn trở lên." if lang == "vi"
                     else f"Only drivers with at least {res['min_base']} orders behind the rate are ranked.")
    return "\n".join(lines) + "\n" + foot


def _clamp_note(res, lang):
    return (f"Dữ liệu chỉ có từ {res['start']} đến {res['end']} trong khoảng bạn hỏi.\n" if lang == "vi"
            else f"The data only covers {res['start']} to {res['end']} of the period asked.\n")


def LABEL_D(lang):
    from .catalog import DISTRICTS
    return [where(d, lang) for d in DISTRICTS]
