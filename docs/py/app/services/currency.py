"""Bangladeshi banknote recognition, counting and counterfeit screening.

Recognition combines two signals:
  1. OCR votes: denomination numerals printed on the note (English and Bangla digits,
     and words such as "এক শত টাকা"), weighted by text height and confidence.
  2. Colour: each note series has a characteristic dominant hue, used as a tie-breaker
     and as a sanity check.

Counterfeit screening is *assistive*: it flags notes that look like photocopies or are
missing printed security text. It does not replace UV, watermark or tactile checks.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np

from ..imaging import hsv_stats, sharpness
from ..ocr import OcrToken
from .bangla import to_english_digits

DENOMINATIONS = (2, 5, 10, 20, 50, 100, 200, 500, 1000)

# Approximate dominant hue (degrees) of each note series. Tune these with photos from your own camera.
NOTE_HUES = {
    2: 95, 5: 30, 10: 340, 20: 120, 50: 25, 100: 210, 200: 140, 500: 285, 1000: 300,
}

WORD_VALUES = {
    "দুই টাকা": 2, "পাঁচ টাকা": 5, "দশ টাকা": 10, "বিশ টাকা": 20, "পঞ্চাশ টাকা": 50,
    "একশত টাকা": 100, "এক শত টাকা": 100, "দুইশত টাকা": 200, "দুই শত টাকা": 200,
    "পাঁচশত টাকা": 500, "পাঁচ শত টাকা": 500, "এক হাজার টাকা": 1000, "এক হাজার": 1000,
    "one hundred": 100, "two hundred": 200, "five hundred": 500, "one thousand": 1000, "fifty": 50,
}

SECURITY_TEXT = ("bangladesh bank", "বাংলাদেশ ব্যাংক", "governor", "গভর্নর", "taka", "টাকা")
SERIAL_RE = re.compile(r"(?:[A-Zক-হ]{1,3}\s?)\d{7}\b")


@dataclass
class NoteResult:
    denomination: int | None
    confidence: float
    votes: dict[int, float] = field(default_factory=dict)
    hue: float = 0.0


def _hue_distance(a: float, b: float) -> float:
    d = abs(a - b) % 360
    return min(d, 360 - d)


def recognise(tokens: list[OcrToken], rgb: np.ndarray) -> NoteResult:
    votes: dict[int, float] = defaultdict(float)
    max_h = max((t.height for t in tokens), default=1) or 1

    for t in tokens:
        text = to_english_digits(t.text).lower().replace(",", "")
        weight = t.confidence * (0.5 + t.height / max_h)
        for num in re.findall(r"\d{1,4}", text):
            value = int(num)
            if value in DENOMINATIONS:
                votes[value] += weight
        for phrase, value in WORD_VALUES.items():
            if phrase in text:
                votes[value] += 1.5 * t.confidence

    hue, _ = hsv_stats(rgb)
    for value in DENOMINATIONS:
        closeness = 1 - _hue_distance(hue, NOTE_HUES[value]) / 180
        if votes:
            if value in votes:
                votes[value] += 0.3 * closeness   # colour only refines OCR evidence
        elif closeness > 0.93:
            votes[value] += 0.2 * closeness       # weak guess when no text was read

    if not votes:
        return NoteResult(None, 0.0, hue=hue)
    best = max(votes, key=votes.get)
    total = sum(votes.values())
    return NoteResult(best, round(votes[best] / total, 3), dict(votes), hue)


@dataclass
class Check:
    name: str
    passed: bool
    detail: str


def screen_counterfeit(tokens: list[OcrToken], rgb: np.ndarray, denomination: int | None) -> tuple[str, float, list[Check]]:
    text = to_english_digits(" ".join(t.text for t in tokens)).lower()
    sharp = sharpness(rgb)
    hue, sat = hsv_stats(rgb)

    has_issuer = any(s in text for s in SECURITY_TEXT[:4])
    has_serial = any(SERIAL_RE.search(to_english_digits(t.text).upper()) for t in tokens)
    checks = [
        Check("security_text", has_issuer,
              "Issuer text (Bangladesh Bank / Governor) found" if has_issuer else "Issuer text not found"),
        Check("serial_number", has_serial,
              "Serial number pattern detected" if has_serial else "Serial number not readable"),
        Check("print_sharpness", sharp > 120, f"Fine print sharpness {sharp:.0f} (photocopies are usually below 120)"),
        Check("colour_saturation", sat > 0.18, f"Colour saturation {sat:.2f} (faded copies are usually below 0.18)"),
    ]
    if denomination:
        ok = _hue_distance(hue, NOTE_HUES[denomination]) < 45
        checks.append(Check("colour_match", ok, f"Dominant hue {hue:.0f}° vs expected {NOTE_HUES[denomination]}°"))

    weights = {"security_text": 0.3, "serial_number": 0.25, "print_sharpness": 0.2,
               "colour_saturation": 0.1, "colour_match": 0.15}
    used = sum(weights[c.name] for c in checks)
    score = round(sum(weights[c.name] for c in checks if c.passed) / used, 2)
    verdict = "likely_genuine" if score >= 0.7 else "suspicious" if score >= 0.4 else "likely_fake"
    return verdict, score, checks
