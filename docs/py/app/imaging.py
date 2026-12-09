"""Image decoding and simple image-quality measurements (Pillow + NumPy only)."""
from __future__ import annotations

import io

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError


class BadImage(ValueError):
    pass


def decode(data: bytes, max_side: int = 1280) -> np.ndarray:
    """Decode upload bytes to an RGB array, fix phone rotation and limit the size."""
    try:
        img = Image.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img).convert("RGB")
    except (UnidentifiedImageError, OSError) as exc:
        raise BadImage("The file is not a readable image") from exc
    img.thumbnail((max_side, max_side))
    return np.asarray(img)


def sharpness(rgb: np.ndarray) -> float:
    """Variance of the Laplacian. Printed photocopies and blurry shots score low."""
    g = rgb.astype(np.float32).mean(axis=2)
    lap = (-4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:])
    return float(lap.var())


def hsv_stats(rgb: np.ndarray) -> tuple[float, float]:
    """Return (dominant hue in degrees, mean saturation 0..1) of the central region."""
    h, w, _ = rgb.shape
    crop = rgb[h // 5: h - h // 5, w // 5: w - w // 5]
    hsv = np.asarray(Image.fromarray(crop).convert("HSV"), dtype=np.float32)
    sat = hsv[..., 1] / 255.0
    colourful = sat > 0.15
    if colourful.sum() < 50:
        return 0.0, float(sat.mean())
    hist, edges = np.histogram(hsv[..., 0][colourful] * 360 / 255, bins=36, range=(0, 360))
    return float(edges[hist.argmax()] + 5), float(sat.mean())
