"""Read the partner's claim file as it arrives: mixed id formats, amounts written
several ways, two date formats, claim types in Vietnamese or English."""
import re
import unicodedata
from datetime import date, datetime

TYPE_WORDS = {
    "cod_missing": ["cod chua doi soat", "cod not received", "cod missing", "chua nhan tien cod"],
    "lost": ["that lac", "lost parcel", "mat hang"],
    "damaged": ["hang be vo", "damaged", "hu hong"],
    "late": ["giao tre", "late delivery", "tre sla"],
    "overcharge": ["tinh sai cuoc", "overcharged", "sai phi"],
}
ORDER_ID = re.compile(r"(?<![a-z0-9])sd[\s\-_]*(\d{6})(?!\d)", re.I)
AMOUNT = re.compile(r"^(\d{1,3}(?:([.,])\d{3})(?:\2\d{3})*|\d+)(?:[.,]00)?\s*(?:vnd|đ|d)?$", re.I)
NEGATION = ("khong ", "not ", "no ")


def fold(text):
    text = unicodedata.normalize("NFD", text or "").replace("đ", "d").replace("Đ", "D")
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return " ".join(text.lower().split())


def claim_type(text):
    """One claim type, or None when the text names none, several, or negates one."""
    t = fold(text)
    kinds = [k for k, words in TYPE_WORDS.items() if any(w in t for w in words)]
    rest = f" {t} "
    for words in TYPE_WORDS.values():
        for w in words:
            rest = rest.replace(w, " ")
    if any(f" {n}" in rest for n in NEGATION):
        return None
    return kinds[0] if len(kinds) == 1 else None


def order_id(text):
    """Exactly one well-formed order id, or None."""
    found = ORDER_ID.findall(text or "")
    return f"SD{found[0]}" if len(found) == 1 else None


def amount(text):
    """Whole VND written with consistent thousands separators; anything else is None."""
    m = AMOUNT.match((text or "").strip())
    return int(re.sub(r"[.,]", "", m.group(1))) if m else None


def filed_on(text):
    text = (text or "").strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    return None


def parse_claim(raw):
    return {
        "claim_no": raw["Claim No"].strip(),
        "order_id": order_id(raw["Ma don"]),
        "type": claim_type(raw["Loai claim"]),
        "type_text": raw["Loai claim"],
        "claimed_vnd": amount(raw["So tien"]),
        "filed_on": filed_on(raw["Ngay gui"]),
    }
