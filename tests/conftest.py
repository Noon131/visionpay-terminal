import io
import os

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

os.environ["MONGO_URL"] = "memory"
os.environ["OCR_ENGINE"] = "none"

from app.main import app, get_ocr  # noqa: E402
from app.ocr import OcrToken  # noqa: E402


class FakeOcr:
    """Returns whatever tokens the test sets, so tests do not need the EasyOCR model."""

    def __init__(self):
        self.tokens: list[OcrToken] = []

    def set_lines(self, *lines: str, height: int = 20):
        self.tokens = [OcrToken(text, 0.95, (10, 10 + i * 30, 200, height)) for i, text in enumerate(lines)]

    def read(self, image):
        return self.tokens


def note_image(hue_rgb=(40, 110, 200), sharp=True, size=(640, 300)) -> bytes:
    """Synthetic 'banknote': coloured background with fine line pattern (sharp) or flat (copy)."""
    img = Image.new("RGB", size, hue_rgb)
    if sharp:
        d = ImageDraw.Draw(img)
        for x in range(0, size[0], 3):
            d.line([(x, 0), (x, size[1])], fill=tuple(max(0, c - 70) for c in hue_rgb))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=95)
    return buf.getvalue()


def grey_image() -> bytes:
    arr = np.full((300, 640, 3), 128, dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def fake_ocr():
    return FakeOcr()


@pytest.fixture
def client(fake_ocr):
    with TestClient(app) as c:
        app.dependency_overrides[get_ocr] = lambda: fake_ocr
        yield c
        app.dependency_overrides.clear()
