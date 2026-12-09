"""Structured data extraction from OCR text: mobile numbers, NID, passport MRZ, payment receipts."""
from __future__ import annotations

import re
from datetime import datetime

from .bangla import to_english_digits

# ---------------------------------------------------------------- mobile numbers

OPERATORS = {
    "013": "Grameenphone", "017": "Grameenphone",
    "014": "Banglalink", "019": "Banglalink",
    "016": "Airtel", "018": "Robi", "015": "Teletalk",
}
MOBILE_RE = re.compile(r"(?:\+?88)?0?1[3-9](?:[\s-]?\d){8}")


def find_mobile_numbers(text: str) -> list[dict]:
    text = to_english_digits(text)
    found: dict[str, dict] = {}
    for m in MOBILE_RE.finditer(text):
        digits = re.sub(r"\D", "", m.group())
        if digits.startswith("88"):
            digits = digits[2:]
        if not digits.startswith("0"):
            digits = "0" + digits
        if len(digits) != 11:
            continue
        found.setdefault(digits, {
            "number": digits,
            "formatted": f"+880 {digits[1:5]}-{digits[5:]}",
            "operator": OPERATORS.get(digits[:3], "Unknown"),
        })
    return list(found.values())


# ---------------------------------------------------------------- dates

_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def parse_date(text: str) -> str | None:
    """Return ISO date for '12 Mar 1999', '12-03-1999', '1999-03-12' or '12/03/99'."""
    t = to_english_digits(text)
    m = re.search(r"(\d{1,2})[\s-]*([A-Za-z]{3})[a-z]*[\s,-]*(\d{4})", t)
    if m and m.group(2).lower() in _MONTHS:
        return f"{int(m.group(3)):04d}-{_MONTHS[m.group(2).lower()]:02d}-{int(m.group(1)):02d}"
    m = re.search(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", t)
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    m = re.search(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})", t)
    if m:
        y = int(m.group(3))
        y += 2000 if y < 50 else 1900 if y < 100 else 0
        return f"{y:04d}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    return None


def _after_label(lines: list[str], labels: tuple[str, ...]) -> str | None:
    """Value after 'Label:' on the same line, or the next line if the label stands alone."""
    for i, line in enumerate(lines):
        low = line.lower()
        for label in labels:
            pos = low.find(label.lower())
            if pos == -1:
                continue
            rest = line[pos + len(label):].strip(" :.-")
            if rest:
                return rest
            if i + 1 < len(lines):
                return lines[i + 1].strip()
    return None


# ---------------------------------------------------------------- national ID card

def parse_nid(text: str) -> dict:
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    flat = to_english_digits(text)
    nid = None
    m = re.search(r"(?:ID\s*NO|NID\s*No|National\s*ID)[^\d]{0,6}([\d ]{10,20})", flat, re.I)
    if m:
        nid = re.sub(r"\s", "", m.group(1))
    else:
        m = re.search(r"\b(\d{17}|\d{13}|\d{10})\b", re.sub(r"(?<=\d) (?=\d)", "", flat))
        nid = m.group(1) if m else None
    if nid and len(nid) not in (10, 13, 17):
        nid = None

    dob_raw = _after_label(lines, ("Date of Birth", "জন্ম তারিখ"))
    return {
        "document_type": "nid",
        "name_en": _after_label(lines, ("Name",)),
        "name_bn": _after_label(lines, ("নাম",)),
        "father": _after_label(lines, ("পিতা", "Father")),
        "mother": _after_label(lines, ("মাতা", "Mother")),
        "date_of_birth": parse_date(dob_raw) if dob_raw else parse_date(text),
        "nid_number": nid,
        "nid_format": {10: "smart card", 13: "old (13 digit)", 17: "old (17 digit)"}.get(len(nid)) if nid else None,
    }


# ---------------------------------------------------------------- passport (ICAO 9303 TD3 MRZ)

def _mrz_check(data: str) -> int:
    weights = (7, 3, 1)
    total = 0
    for i, ch in enumerate(data):
        if ch.isdigit():
            v = int(ch)
        elif ch.isalpha():
            v = ord(ch.upper()) - 55
        else:
            v = 0
        total += v * weights[i % 3]
    return total % 10


def _mrz_date(yymmdd: str, future: bool) -> str | None:
    if not yymmdd.isdigit():
        return None
    yy, mm, dd = int(yymmdd[:2]), int(yymmdd[2:4]), int(yymmdd[4:])
    century = 2000 if (future or yy <= datetime.now().year % 100) else 1900
    try:
        return datetime(century + yy, mm, dd).date().isoformat()
    except ValueError:
        return None


def parse_passport(text: str) -> dict | None:
    candidates = [re.sub(r"\s", "", l).upper().replace("«", "<") for l in text.splitlines()]
    candidates = [c for c in candidates if len(c) >= 40 and "<" in c]
    line1 = next((c for c in candidates if c.startswith("P")), None)
    line2 = next((c for c in candidates if c is not line1 and re.match(r"[A-Z0-9<]{9}\d[A-Z<]{3}\d{6}", c)), None)
    if not line1 or not line2:
        return None
    line1, line2 = line1[:44].ljust(44, "<"), line2[:44].ljust(44, "<")

    names = line1[5:].split("<<", 1)
    number, dob, expiry, personal = line2[0:9], line2[13:19], line2[21:27], line2[28:42]
    checks = {
        "passport_number": _mrz_check(number) == int(line2[9]) if line2[9].isdigit() else False,
        "date_of_birth": _mrz_check(dob) == int(line2[19]) if line2[19].isdigit() else False,
        "expiry_date": _mrz_check(expiry) == int(line2[27]) if line2[27].isdigit() else False,
    }
    composite = line2[0:10] + line2[13:20] + line2[21:43]
    checks["composite"] = line2[43].isdigit() and _mrz_check(composite) == int(line2[43])
    return {
        "document_type": "passport",
        "issuing_country": line1[2:5].replace("<", ""),
        "surname": names[0].replace("<", " ").strip(),
        "given_names": names[1].replace("<", " ").strip() if len(names) > 1 else "",
        "passport_number": number.replace("<", ""),
        "nationality": line2[10:13].replace("<", ""),
        "date_of_birth": _mrz_date(dob, future=False),
        "sex": {"M": "Male", "F": "Female"}.get(line2[20], "Unspecified"),
        "expiry_date": _mrz_date(expiry, future=True),
        "personal_number": personal.replace("<", "") or None,
        "mrz_valid": all(checks.values()),
        "mrz_checks": checks,
    }


# ---------------------------------------------------------------- payment receipts

PROVIDERS = {"bkash": "bKash", "বিকাশ": "bKash", "nagad": "Nagad", "নগদ": "Nagad",
             "rocket": "Rocket", "upay": "Upay", "visa": "Card", "mastercard": "Card"}


def _amount(s: str) -> float:
    return float(s.replace(",", ""))


def parse_receipt(text: str) -> dict:
    flat = to_english_digits(text)
    low = flat.lower()
    provider = next((v for k, v in PROVIDERS.items() if k in low), None)

    trx = re.search(r"(?:trx\s*id|transaction\s*id|txn\s*id|ট্রানজেকশন\s*আইডি)\s*[:#-]?\s*([A-Z0-9]{8,12})", flat, re.I)
    amount = re.search(r"(?:amount|total|paid|টাকার পরিমাণ|মোট)\s*[:]?\s*(?:tk\.?|bdt|৳)?\s*([\d,]+(?:\.\d{1,2})?)", flat, re.I)
    fee = re.search(r"(?:fee|charge)\s*[:]?\s*(?:tk\.?|bdt|৳)?\s*([\d,]+(?:\.\d{1,2})?)", flat, re.I)
    balance = re.search(r"balance\s*[:]?\s*(?:tk\.?|bdt|৳)?\s*([\d,]+(?:\.\d{1,2})?)", flat, re.I)
    numbers = find_mobile_numbers(flat)
    return {
        "document_type": "receipt",
        "provider": provider,
        "transaction_id": trx.group(1).upper() if trx else None,
        "amount": _amount(amount.group(1)) if amount else None,
        "fee": _amount(fee.group(1)) if fee else None,
        "balance": _amount(balance.group(1)) if balance else None,
        "date": parse_date(flat),
        "counterparty": numbers[0]["number"] if numbers else None,
    }


def detect_document_type(text: str) -> str:
    up = re.sub(r"\s", "", text.upper())
    low = text.lower()
    if re.search(r"P[A-Z<][A-Z]{3}[A-Z<]+<<", up):
        return "passport"
    if any(k in low for k in ("national id", "nid", "জাতীয় পরিচয়", "date of birth")):
        return "nid"
    if any(k in low for k in ("trxid", "trx id", "transaction", "bkash", "nagad", "amount", "receipt")):
        return "receipt"
    return "unknown"


def parse_document(text: str, kind: str = "auto") -> dict:
    if kind == "auto":
        kind = detect_document_type(text)
    if kind == "passport":
        return parse_passport(text) or {"document_type": "passport", "error": "Machine-readable zone (MRZ) not found"}
    if kind == "nid":
        return parse_nid(text)
    if kind == "receipt":
        return parse_receipt(text)
    return {"document_type": "unknown"}
