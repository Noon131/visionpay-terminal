"""Draw the sample images used by the GitHub Pages demo (web/demo/samples/).

The notes are plain SPECIMEN cards with the text a real note carries, not copies of real banknote art.
"""
import colorsys
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[1] / "web" / "demo" / "samples"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def font(path, size):
    return ImageFont.truetype(path, size)


def rgb(h, s, v):
    return tuple(int(c * 255) for c in colorsys.hsv_to_rgb(h / 360, s, v))


def note(value, words, hue, serial):
    random.seed(value)
    W, H = 1100, 520
    img = Image.new("RGB", (W, H), rgb(hue, 0.45, 0.92))
    d = ImageDraw.Draw(img)
    for x in range(-H, W, 7):                       # fine guilloche-like lines keep the print sharp
        d.line([(x, 0), (x + H, H)], fill=rgb(hue, 0.6, 0.8), width=1)
    for y in range(0, H, 9):
        d.line([(0, y), (W, y + 30)], fill=rgb(hue + 8, 0.5, 0.86), width=1)
    d.rounded_rectangle([18, 18, W - 18, H - 18], 26, outline=rgb(hue, 0.85, 0.45), width=6)
    d.rounded_rectangle([40, 120, W - 40, 400], 20, fill=rgb(hue, 0.18, 0.98))
    ink = rgb(hue, 0.9, 0.35)
    d.text((60, 36), "BANGLADESH BANK", font=font(BOLD, 52), fill=ink)
    d.text((W - 260, 40), str(value), font=font(BOLD, 70), fill=ink)
    d.text((80, 150), str(value), font=font(BOLD, 170), fill=ink)
    d.text((540, 190), words, font=font(BOLD, 46), fill=ink)
    d.text((540, 260), "TAKA", font=font(BOLD, 46), fill=ink)
    d.text((80, 340), "SPECIMEN · DEMO ONLY", font=font(BOLD, 34), fill=rgb(0, 0.8, 0.7))
    d.text((60, 430), serial, font=font(BOLD, 44), fill=ink)
    d.text((W - 330, 440), "GOVERNOR", font=font(BOLD, 40), fill=ink)
    return img


def card(lines, size=(1100, 620), bg=(250, 250, 247)):
    img = Image.new("RGB", size, bg)
    d = ImageDraw.Draw(img)
    y = 50
    for text, sz, bold in lines:
        d.text((70, y), text, font=font(BOLD if bold else REG, sz), fill=(25, 25, 30))
        y += int(sz * 1.45)
    return img


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    note(500, "FIVE HUNDRED", 285, "KA 4827153").save(OUT / "note-500.jpg", quality=92)
    note(100, "ONE HUNDRED", 210, "GA 7310264").save(OUT / "note-100.jpg", quality=92)
    card([("RAHIM TELECOM", 64, True), ("Flexiload · bKash · Nagad", 40, False), ("", 30, False),
          ("Call: 01712-345678", 60, True), ("WhatsApp: 01812345678", 60, True)]).save(OUT / "mobile.jpg", quality=92)
    card([("bKash", 60, True), ("Send Money", 44, False), ("To: 01812345678", 44, False),
          ("Amount: Tk 1,500.00", 44, True), ("Fee: Tk 0.00", 44, False), ("Balance: Tk 3,250.50", 44, False),
          ("TrxID: BJK7Q2M9XA", 44, True), ("Date: 12 Mar 2026", 44, False)], size=(1100, 760)).save(OUT / "receipt.jpg", quality=92)


if __name__ == "__main__":
    main()
