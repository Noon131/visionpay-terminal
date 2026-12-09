"""Bangla text helpers: digit conversion and number-to-words for voice output."""
from __future__ import annotations

BN_DIGITS = "০১২৩৪৫৬৭৮৯"
_TO_EN = str.maketrans(BN_DIGITS, "0123456789")
_TO_BN = str.maketrans("0123456789", BN_DIGITS)

_UNDER_100 = (
    "শূন্য এক দুই তিন চার পাঁচ ছয় সাত আট নয় "
    "দশ এগারো বারো তেরো চৌদ্দ পনেরো ষোলো সতেরো আঠারো উনিশ "
    "বিশ একুশ বাইশ তেইশ চব্বিশ পঁচিশ ছাব্বিশ সাতাশ আঠাশ ঊনত্রিশ "
    "ত্রিশ একত্রিশ বত্রিশ তেত্রিশ চৌত্রিশ পঁয়ত্রিশ ছত্রিশ সাঁইত্রিশ আটত্রিশ ঊনচল্লিশ "
    "চল্লিশ একচল্লিশ বিয়াল্লিশ তেতাল্লিশ চুয়াল্লিশ পঁয়তাল্লিশ ছেচল্লিশ সাতচল্লিশ আটচল্লিশ ঊনপঞ্চাশ "
    "পঞ্চাশ একান্ন বাহান্ন তিপ্পান্ন চুয়ান্ন পঞ্চান্ন ছাপ্পান্ন সাতান্ন আটান্ন ঊনষাট "
    "ষাট একষট্টি বাষট্টি তেষট্টি চৌষট্টি পঁয়ষট্টি ছেষট্টি সাতষট্টি আটষট্টি ঊনসত্তর "
    "সত্তর একাত্তর বাহাত্তর তিয়াত্তর চুয়াত্তর পঁচাত্তর ছিয়াত্তর সাতাত্তর আটাত্তর ঊনআশি "
    "আশি একাশি বিরাশি তিরাশি চুরাশি পঁচাশি ছিয়াশি সাতাশি আটাশি ঊননব্বই "
    "নব্বই একানব্বই বিরানব্বই তিরানব্বই চুরানব্বই পঁচানব্বই ছিয়ানব্বই সাতানব্বই আটানব্বই নিরানব্বই"
).split()
assert len(_UNDER_100) == 100


def to_english_digits(text: str) -> str:
    return text.translate(_TO_EN)


def to_bangla_digits(text: str | int) -> str:
    return str(text).translate(_TO_BN)


def number_to_words(n: int) -> str:
    """1550 -> 'এক হাজার পাঁচশো পঞ্চাশ' (Indian system: হাজার, লাখ, কোটি)."""
    if n < 0:
        return "ঋণাত্মক " + number_to_words(-n)
    if n < 100:
        return _UNDER_100[n]
    parts: list[str] = []
    for value, name in ((10_000_000, "কোটি"), (100_000, "লাখ"), (1_000, "হাজার")):
        if n >= value:
            parts.append(f"{number_to_words(n // value)} {name}")
            n %= value
    if n >= 100:
        parts.append(_UNDER_100[n // 100] + "শো")
        n %= 100
    if n:
        parts.append(_UNDER_100[n])
    return " ".join(parts)


def taka(n: int) -> str:
    return f"{number_to_words(n)} টাকা"
