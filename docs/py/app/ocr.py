"""OCR engine abstraction.

EasyOCR is loaded lazily (the model download is ~100 MB on first run) and is shared
across requests. Tests and offline development can swap in any object with the same
``read`` method.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Protocol

import numpy as np


@dataclass
class OcrToken:
    text: str
    confidence: float
    box: tuple[int, int, int, int]  # x, y, width, height

    @property
    def height(self) -> int:
        return self.box[3]


class OcrEngine(Protocol):
    def read(self, image: np.ndarray) -> list[OcrToken]: ...


class EasyOcrEngine:
    """Bangla + English text recognition with EasyOCR."""

    def __init__(self, gpu: bool = False) -> None:
        self._gpu = gpu
        self._reader = None
        self._lock = threading.Lock()

    def _get_reader(self):
        with self._lock:
            if self._reader is None:
                import easyocr  # imported here so the app starts quickly

                self._reader = easyocr.Reader(["bn", "en"], gpu=self._gpu)
            return self._reader

    def read(self, image: np.ndarray) -> list[OcrToken]:
        tokens: list[OcrToken] = []
        for points, text, conf in self._get_reader().readtext(image):
            xs = [int(p[0]) for p in points]
            ys = [int(p[1]) for p in points]
            tokens.append(OcrToken(text=text.strip(), confidence=float(conf),
                                   box=(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))))
        return [t for t in tokens if t.text]


class DisabledOcrEngine:
    """Used when OCR_ENGINE=none: returns no text so the UI and API can still be exercised."""

    def read(self, image: np.ndarray) -> list[OcrToken]:
        return []


def build_engine(name: str, gpu: bool = False) -> OcrEngine:
    if name == "easyocr":
        return EasyOcrEngine(gpu=gpu)
    if name == "none":
        return DisabledOcrEngine()
    raise ValueError(f"Unknown OCR engine: {name}")


def full_text(tokens: list[OcrToken]) -> str:
    """Join tokens in reading order (top-to-bottom, then left-to-right)."""
    if not tokens:
        return ""
    rows: list[list[OcrToken]] = []
    for t in sorted(tokens, key=lambda t: (t.box[1], t.box[0])):
        if rows and abs(rows[-1][0].box[1] - t.box[1]) < max(8, t.height // 2):
            rows[-1].append(t)
        else:
            rows.append([t])
    return "\n".join(" ".join(t.text for t in sorted(r, key=lambda t: t.box[0])) for r in rows)
