"""Browser bridge for the GitHub Pages demo.

Runs inside Pyodide (Python compiled to WebAssembly). It answers the same /api routes as
app/main.py, using the same recognition and extraction code, but with OCR words supplied
by Tesseract.js in the browser instead of EasyOCR on a server.
"""
from __future__ import annotations

import json
from dataclasses import asdict

from app.db import MemoryRepository
from app.imaging import BadImage, decode
from app.ocr import OcrToken, full_text
from app.services import bangla, currency, extractors

repo = MemoryRepository()


class HttpError(Exception):
    def __init__(self, status: int, detail: str) -> None:
        self.status, self.detail = status, detail


def _tokens(words_json: str) -> list[OcrToken]:
    tokens = []
    for w in json.loads(words_json or "[]"):
        text = (w.get("text") or "").strip()
        if text:
            tokens.append(OcrToken(text, float(w.get("conf", 0)) / 100, tuple(int(v) for v in w["box"])))
    return tokens


def _image(img):
    if img is None:
        raise HttpError(400, "No image")
    try:
        return decode(img.to_bytes() if hasattr(img, "to_bytes") else bytes(img), 1280)
    except BadImage as exc:
        raise HttpError(400, str(exc)) from exc


async def _session_or_404(session_id: str) -> dict:
    s = await repo.get_session(session_id)
    if not s:
        raise HttpError(404, "Session not found")
    return s


async def _route(method: str, path: str, q: dict, session_id, img, words_json: str):
    parts = path.strip("/").split("/")  # ["api", ...]

    if path == "/api/cash/sessions" and method == "POST":
        return await repo.create_session()
    if parts[:3] == ["api", "cash", "sessions"] and len(parts) == 4 and method == "GET":
        return await _session_or_404(parts[3])
    if parts[:3] == ["api", "cash", "sessions"] and len(parts) == 5 and parts[4] == "undo":
        s = await repo.undo_note(parts[3])
        if not s:
            raise HttpError(404, "Session not found")
        return {"session": s, "speech": f"শেষ নোট বাদ দেওয়া হয়েছে। মোট {bangla.taka(s['total'])}"}
    if path == "/api/history":
        return await repo.history(int(q.get("limit", 20)))
    if path == "/api/health":
        return {"status": "ok", "ocr": "tesseract.js", "storage": "memory"}

    if path == "/api/cash/scan":
        rgb, tokens = _image(img), _tokens(words_json)
        note = currency.recognise(tokens, rgb)
        if not session_id or not await repo.get_session(session_id):
            session_id = (await repo.create_session())["id"]
        if note.denomination is None or note.confidence < 0.35:
            return {"recognised": False, "session": await repo.get_session(session_id),
                    "speech": "নোটটি চেনা যায়নি। আবার ভালো আলোতে নোটটি ধরুন।"}
        session = await repo.add_note(session_id, note.denomination)
        await repo.log_scan("cash", {"denomination": note.denomination, "confidence": note.confidence})
        return {"recognised": True, "denomination": note.denomination, "confidence": note.confidence,
                "session": session,
                "speech": f"{bangla.taka(note.denomination)}র নোট। মোট {bangla.taka(session['total'])}।"}

    if path == "/api/cash/verify":
        rgb, tokens = _image(img), _tokens(words_json)
        note = currency.recognise(tokens, rgb)
        verdict, score, checks = currency.screen_counterfeit(tokens, rgb, note.denomination)
        speech = {"likely_genuine": "নোটটি আসল বলে মনে হচ্ছে।",
                  "suspicious": "সতর্কতা! নোটটি সন্দেহজনক। হাতে যাচাই করুন।",
                  "likely_fake": "সতর্কতা! নোটটি জাল হতে পারে।"}[verdict]
        result = {"denomination": note.denomination, "verdict": verdict, "score": score,
                  "checks": [asdict(c) for c in checks]}
        await repo.log_scan("verify", result)
        return {**result, "speech": speech}

    if path == "/api/scan/mobile":
        _image(img)
        text = full_text(_tokens(words_json))
        numbers = extractors.find_mobile_numbers(text)
        await repo.log_scan("mobile", {"numbers": numbers})
        if numbers:
            spoken = " ".join(bangla.to_bangla_digits(n["number"]) for n in numbers[:3])
            speech = f"{bangla.number_to_words(len(numbers))}টি নম্বর পাওয়া গেছে। {spoken}"
        else:
            speech = "কোনো মোবাইল নম্বর পাওয়া যায়নি।"
        return {"numbers": numbers, "raw_text": text, "speech": speech}

    if path == "/api/scan/document":
        _image(img)
        text = full_text(_tokens(words_json))
        fields = extractors.parse_document(text, q.get("kind", "auto"))
        await repo.log_scan("document", fields)
        names = {"nid": "জাতীয় পরিচয়পত্র", "passport": "পাসপোর্ট", "receipt": "পেমেন্ট রসিদ"}
        doc = fields.get("document_type")
        speech = f"{names[doc]} পড়া হয়েছে।" if doc in names and "error" not in fields else "ডকুমেন্টটি পড়া যায়নি।"
        if doc == "receipt" and fields.get("amount"):
            speech += f" পরিমাণ {bangla.taka(int(fields['amount']))}।"
        return {"fields": fields, "raw_text": text, "speech": speech}

    raise HttpError(404, "Not found")


async def handle(method, path, query_json, session_id, img, words_json) -> str:
    try:
        body = await _route(method, path, json.loads(query_json or "{}"), session_id, img, words_json)
        status = 200
    except HttpError as exc:
        status, body = exc.status, {"detail": exc.detail}
    return json.dumps([status, body], ensure_ascii=False,
                      default=lambda o: o.isoformat() if hasattr(o, "isoformat") else str(o))
