"""VisionPay Terminal - FastAPI application."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .db import MemoryRepository, MongoRepository, Repository
from .imaging import BadImage, decode
from .ocr import OcrEngine, build_engine, full_text
from .services import bangla, currency, extractors

log = logging.getLogger("visionpay")
STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    app.state.ocr = build_engine(settings.ocr_engine, settings.ocr_gpu)
    if settings.mongo_url == "memory":
        app.state.repo = MemoryRepository()
    else:
        repo = MongoRepository(settings.mongo_url, settings.mongo_db)
        try:
            await repo.init()
            app.state.repo = repo
        except Exception as exc:  # pragma: no cover - depends on the environment
            log.warning("MongoDB not reachable (%s); using in-memory storage", exc)
            app.state.repo = MemoryRepository()
    yield


app = FastAPI(title="VisionPay Terminal", version="1.0.0",
              description="Camera-based, Bangla-voice cash and document assistant", lifespan=lifespan)


def get_repo(request: Request) -> Repository:
    return request.app.state.repo


def get_ocr(request: Request) -> OcrEngine:
    return request.app.state.ocr


async def read_image(file: UploadFile):
    settings = get_settings()
    data = await file.read()
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"Image is larger than {settings.max_upload_mb} MB")
    try:
        return decode(data, settings.max_image_side)
    except BadImage as exc:
        raise HTTPException(400, str(exc)) from exc


# ------------------------------------------------------------------ cash

@app.post("/api/cash/sessions", tags=["cash"])
async def new_session(repo: Repository = Depends(get_repo)):
    return await repo.create_session()


@app.get("/api/cash/sessions/{session_id}", tags=["cash"])
async def get_session(session_id: str, repo: Repository = Depends(get_repo)):
    s = await repo.get_session(session_id)
    if not s:
        raise HTTPException(404, "Session not found")
    return s


@app.post("/api/cash/sessions/{session_id}/undo", tags=["cash"])
async def undo(session_id: str, repo: Repository = Depends(get_repo)):
    s = await repo.undo_note(session_id)
    if not s:
        raise HTTPException(404, "Session not found")
    return {"session": s, "speech": f"শেষ নোট বাদ দেওয়া হয়েছে। মোট {bangla.taka(s['total'])}"}


@app.post("/api/cash/scan", tags=["cash"])
async def scan_note(file: UploadFile = File(...), session_id: str | None = Form(None),
                    repo: Repository = Depends(get_repo), ocr: OcrEngine = Depends(get_ocr)):
    """Recognise one banknote and add it to the counting session."""
    rgb = await read_image(file)
    tokens = await run_in_threadpool(ocr.read, rgb)
    note = currency.recognise(tokens, rgb)

    if not session_id or not await repo.get_session(session_id):
        session_id = (await repo.create_session())["id"]

    if note.denomination is None or note.confidence < 0.35:
        session = await repo.get_session(session_id)
        return {"recognised": False, "session": session,
                "speech": "নোটটি চেনা যায়নি। আবার ভালো আলোতে নোটটি ধরুন।"}

    session = await repo.add_note(session_id, note.denomination)
    await repo.log_scan("cash", {"denomination": note.denomination, "confidence": note.confidence})
    return {
        "recognised": True,
        "denomination": note.denomination,
        "confidence": note.confidence,
        "session": session,
        "speech": f"{bangla.taka(note.denomination)}র নোট। মোট {bangla.taka(session['total'])}।",
    }


@app.post("/api/cash/verify", tags=["cash"])
async def verify_note(file: UploadFile = File(...), repo: Repository = Depends(get_repo),
                      ocr: OcrEngine = Depends(get_ocr)):
    """Assistive counterfeit screening of one banknote."""
    rgb = await read_image(file)
    tokens = await run_in_threadpool(ocr.read, rgb)
    note = currency.recognise(tokens, rgb)
    verdict, score, checks = currency.screen_counterfeit(tokens, rgb, note.denomination)
    speech = {
        "likely_genuine": "নোটটি আসল বলে মনে হচ্ছে।",
        "suspicious": "সতর্কতা! নোটটি সন্দেহজনক। হাতে যাচাই করুন।",
        "likely_fake": "সতর্কতা! নোটটি জাল হতে পারে।",
    }[verdict]
    result = {"denomination": note.denomination, "verdict": verdict, "score": score,
              "checks": [asdict(c) for c in checks]}
    await repo.log_scan("verify", result)
    return {**result, "speech": speech}


# ------------------------------------------------------------------ text

@app.post("/api/scan/mobile", tags=["text"])
async def scan_mobile(file: UploadFile = File(...), repo: Repository = Depends(get_repo),
                      ocr: OcrEngine = Depends(get_ocr)):
    """Find Bangladeshi mobile numbers in a photo (written, printed or on a screen)."""
    rgb = await read_image(file)
    text = full_text(await run_in_threadpool(ocr.read, rgb))
    numbers = extractors.find_mobile_numbers(text)
    await repo.log_scan("mobile", {"numbers": numbers})
    if numbers:
        spoken = " ".join(bangla.to_bangla_digits(n["number"]) for n in numbers[:3])
        speech = f"{bangla.number_to_words(len(numbers))}টি নম্বর পাওয়া গেছে। {spoken}"
    else:
        speech = "কোনো মোবাইল নম্বর পাওয়া যায়নি।"
    return {"numbers": numbers, "raw_text": text, "speech": speech}


@app.post("/api/scan/document", tags=["text"])
async def scan_document(file: UploadFile = File(...),
                        kind: Literal["auto", "nid", "passport", "receipt"] = Query("auto"),
                        repo: Repository = Depends(get_repo), ocr: OcrEngine = Depends(get_ocr)):
    """Extract fields from an NID card, passport (MRZ) or payment receipt."""
    rgb = await read_image(file)
    text = full_text(await run_in_threadpool(ocr.read, rgb))
    fields = extractors.parse_document(text, kind)
    await repo.log_scan("document", fields)
    names = {"nid": "জাতীয় পরিচয়পত্র", "passport": "পাসপোর্ট", "receipt": "পেমেন্ট রসিদ"}
    doc = fields.get("document_type")
    speech = f"{names[doc]} পড়া হয়েছে।" if doc in names and "error" not in fields else "ডকুমেন্টটি পড়া যায়নি।"
    if doc == "receipt" and fields.get("amount"):
        speech += f" পরিমাণ {bangla.taka(int(fields['amount']))}।"
    return {"fields": fields, "raw_text": text, "speech": speech}


# ------------------------------------------------------------------ misc

@app.get("/api/history", tags=["misc"])
async def history(limit: int = Query(20, ge=1, le=100), repo: Repository = Depends(get_repo)):
    return await repo.history(limit)


@app.get("/api/health", tags=["misc"])
async def health(request: Request):
    return {"status": "ok", "storage": type(request.app.state.repo).__name__,
            "ocr": type(request.app.state.ocr).__name__}


@app.get("/", include_in_schema=False)
async def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
