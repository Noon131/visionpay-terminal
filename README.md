<div align="center">

# 💵 VisionPay Terminal

### A camera-based, Bangla-voice AI assistant for counting cash, screening fake notes and reading documents

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![EasyOCR](https://img.shields.io/badge/EasyOCR-Bangla%20%2B%20English-FF6F00?style=for-the-badge)
![MongoDB](https://img.shields.io/badge/MongoDB-47A248?style=for-the-badge&logo=mongodb&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-2ea44f?style=for-the-badge)

🏆 **Built for the AI Dev Fest 2026 AI Hackathon**<br>
👨‍🏫 Guided by **Dr. Md. Akhtaruzzaman**

[🌐 Live Demo](https://noon131.github.io/visionpay-terminal/)

</div>

VisionPay Terminal turns any laptop or phone camera into a talking cash counter. Show it Bangladeshi banknotes, mobile numbers or documents, and it reads them with **EasyOCR**, works out what it sees, and **speaks the result in Bangla**. It is built for shopkeepers who handle a lot of cash and for visually impaired users who need a second pair of eyes.

<div align="center">
<img src="assets/cash-count.png" alt="Cash counting screen with a running total and per-note breakdown" width="100%">
</div>

## 📑 Contents

[Overview](#-overview) · [Live demo](#-live-demo) · [Gallery](#-gallery) · [Features](#-features) · [How it works](#-how-it-works) · [Installation](#%EF%B8%8F-installation) · [API](#-api) · [Tests](#-tests) · [Project structure](#-project-structure) · [Privacy](#-privacy) · [Author](#-author) · [Acknowledgement](#-acknowledgement) · [License](#-license)

## 📌 Overview

Counting cash by hand is slow, and fake notes are hard to spot in a busy shop. For a visually impaired person it is harder still. VisionPay Terminal helps with both:

- The **camera** reads each note and keeps a running total, so nothing needs to be counted twice.
- A **counterfeit screen** flags notes that look like photocopies or are missing security print.
- Every result is **spoken in Bangla**, and the app listens to **Bangla voice commands**, so it can be used without looking at the screen.

## 🌐 Live demo

**[noon131.github.io/visionpay-terminal](https://noon131.github.io/visionpay-terminal/)** runs the whole app in your browser, with no install and no server:

- **Tesseract.js** reads the text in the photo (Bangla + English).
- **Pyodide** runs this repository's own Python code (`app/services`, `app/imaging`) on the result.
- Images never leave your device.

Allow the camera, or tap one of the sample images (৳500 note, ৳100 note, mobile number, bKash receipt). The first load takes 20 to 40 seconds while the models download. The full app with EasyOCR and MongoDB is more accurate; run it with Docker as shown below.

The demo is built from `app/static` and `web/demo` with `python scripts/build_pages.py`.

## 📸 Gallery

### Cash counting
Show notes one by one. Each note is recognised and added to the total, with a breakdown by denomination.

<img src="assets/cash-count.png" alt="Cash counting screen" width="100%">

### Fake note screening
Five checks give a score and a verdict: likely genuine, suspicious or likely fake.

<img src="assets/fake-check.png" alt="Fake note screening result" width="100%">

## ✨ Features

### 💵 Cash counting
- Recognises Bangladeshi notes from OCR (English and Bangla digits and words such as "পাঁচশত টাকা") and the note's colour
- Running total with per-note breakdown, undo and new session
- Spoken total, e.g. *"একশো টাকার নোট। মোট ছয়শো টাকা।"*

### 🛡️ Fake note screening
- Issuer text, serial number pattern, fine-print sharpness, colour saturation and colour match
- Score out of 100 with a clear verdict
- An assistive check: watermark, security thread and UV still matter

### 📱 Mobile number scanning
- Finds Bangladeshi mobile numbers in English or Bangla digits
- Names the operator, with copy and call buttons

### 🪪 Document reading
- NID card fields (name, parents, date of birth, NID number)
- Passport MRZ with check-digit validation
- bKash, Nagad and card payment receipts

### 🔊 Accessibility
- Bangla speech output for every result
- Bangla voice commands: "স্ক্যান", "মোট কত", "জাল নোট যাচাই"
- Keyboard shortcut: <kbd>Space</kbd> to scan

## 🔄 How it works

```
Browser (camera + Web Speech API)
   │  JPEG frame
   ▼
FastAPI ──► EasyOCR (bn + en) ──► tokens with boxes
   │                                 │
   │            ┌────────────────────┴──────────────────────┐
   │            ▼                    ▼                      ▼
   │   currency.recognise   currency.screen_counterfeit   extractors (mobile / NID / MRZ / receipt)
   │   (OCR votes + colour)  (issuer text, serial, sharpness,
   │                          saturation, colour match)
   ▼
MongoDB (cash sessions, scan history) ──► JSON + Bangla speech text ──► browser speaks it
```

**Denomination recognition** combines OCR evidence (numerals in English and Bangla digits and words such as
"পাঁচশত টাকা", weighted by text size and confidence) with the note's dominant colour.

**Counterfeit screening** scores five checks: issuer text (Bangladesh Bank / Governor), serial number
pattern, fine-print sharpness (variance of the Laplacian; photocopies score low), colour saturation and
whether the colour matches the recognised note. It is an *assistive* check and does not replace
watermark, security thread or UV inspection.

**Denomination recognition** combines OCR evidence (numerals in English and Bangla digits and words, weighted by text size and confidence) with the note's dominant colour.

**Counterfeit screening** scores five checks: issuer text (Bangladesh Bank / Governor), serial number pattern, fine-print sharpness (variance of the Laplacian; photocopies score low), colour saturation, and whether the colour matches the recognised note.

## ⚙️ Installation

### Get the code

```bash
git clone https://github.com/Noon131/visionpay-terminal.git
cd visionpay-terminal
```

### With Docker (includes MongoDB and the OCR models)

```bash
docker compose up --build
# open http://localhost:8000
```

### Locally

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # edit MONGO_URL if needed
uvicorn app.main:app --reload
```

- If MongoDB is not running, the app falls back to in-memory storage automatically.
- The first start downloads the EasyOCR models (about 100 MB).
- Set `OCR_ENGINE=none` to work on the UI without loading OCR.
- The camera needs `localhost` or HTTPS. Voice commands work in Chrome and Edge. For Bangla speech output, install a Bangla voice (Windows: Settings › Time & language › Speech, or use Chrome on Android).

Interactive API docs: <http://localhost:8000/docs>

## 🔌 API

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/cash/scan` | Recognise one note, add to the session (`file`, optional `session_id`) |
| POST | `/api/cash/verify` | Counterfeit screening for one note |
| POST | `/api/cash/sessions` | Start a new counting session |
| GET | `/api/cash/sessions/{id}` | Session total and breakdown |
| POST | `/api/cash/sessions/{id}/undo` | Remove the last note |
| POST | `/api/scan/mobile` | Find mobile numbers in an image |
| POST | `/api/scan/document?kind=auto\|nid\|passport\|receipt` | Extract document fields |
| GET | `/api/history` | Recent scans |

Example response from `/api/cash/scan`:

```json
{
  "recognised": true,
  "denomination": 500,
  "confidence": 0.91,
  "session": { "id": "a1b2c3d4e5f6", "count": 2, "total": 600, "breakdown": { "500": 1, "100": 1 } },
  "speech": "পাঁচশো টাকার নোট। মোট ছয়শো টাকা।"
}
```

## 🧪 Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

The tests replace EasyOCR with a fake engine, so they run in under a second without a model download. They cover Bangla number-to-words, mobile number formats, the ICAO passport specimen MRZ, NID and receipt parsing, cash sessions, counterfeit screening and every API endpoint.

## 📁 Project structure

```
app/
  main.py               FastAPI routes
  config.py             settings from environment variables
  ocr.py                EasyOCR wrapper and reading-order text joining
  imaging.py            image decoding, sharpness and colour statistics
  db.py                 MongoDB (Motor) and in-memory repositories
  services/
    currency.py         denomination recognition and counterfeit screening
    extractors.py       mobile, NID, passport MRZ and receipt parsers
    bangla.py           Bangla digits and number-to-words for speech
  static/               web UI (camera, voice, results)
web/demo/               browser backend for the GitHub Pages demo (Pyodide + Tesseract.js)
docs/                   built demo served by GitHub Pages
scripts/                demo build and sample image scripts
tests/                  pytest suite
```

## 🔒 Privacy

Images are processed in memory and are never stored. Only the extracted result of each scan is saved in the history collection; clear it with `db.scans.deleteMany({})` in the Mongo shell.

## 👩‍💻 Author

**Mubas Sera Noon**
Department of CSE, Daffodil International University
[GitHub @Noon131](https://github.com/Noon131) · [Portfolio](https://noon131.github.io)

Repository maintained by **Mubas Sera Noon**: [GitHub @Noon131](https://github.com/Noon131)

📦 **Repository:** <https://github.com/Noon131/visionpay-terminal>

```bash
git clone https://github.com/Noon131/visionpay-terminal.git
```

## 🙏 Acknowledgement

Built for the **AI Dev Fest 2026** AI Hackathon, under the guidance of **Dr. Md. Akhtaruzzaman**.

## 📜 License

Released under the [MIT License](LICENSE).

<div align="center">
<sub>VisionPay Terminal: see the money, hear the total.</sub>
</div>
