"""Persistence layer. MongoDB (via Motor) in production, an in-memory store for tests/demo."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Protocol


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Repository(Protocol):
    async def create_session(self) -> dict: ...
    async def get_session(self, session_id: str) -> dict | None: ...
    async def add_note(self, session_id: str, denomination: int) -> dict | None: ...
    async def undo_note(self, session_id: str) -> dict | None: ...
    async def log_scan(self, kind: str, result: dict[str, Any]) -> str: ...
    async def history(self, limit: int = 20) -> list[dict]: ...


def _summary(session: dict) -> dict:
    notes: list[int] = session["notes"]
    breakdown: dict[str, int] = {}
    for n in sorted(set(notes), reverse=True):
        breakdown[str(n)] = notes.count(n)
    return {"id": session["_id"], "created_at": session["created_at"], "count": len(notes),
            "total": sum(notes), "breakdown": breakdown, "notes": notes}


class MemoryRepository:
    def __init__(self) -> None:
        self.sessions: dict[str, dict] = {}
        self.scans: list[dict] = []

    async def create_session(self) -> dict:
        s = {"_id": uuid.uuid4().hex[:12], "created_at": _now(), "notes": []}
        self.sessions[s["_id"]] = s
        return _summary(s)

    async def get_session(self, session_id: str) -> dict | None:
        s = self.sessions.get(session_id)
        return _summary(s) if s else None

    async def add_note(self, session_id: str, denomination: int) -> dict | None:
        s = self.sessions.get(session_id)
        if not s:
            return None
        s["notes"].append(denomination)
        return _summary(s)

    async def undo_note(self, session_id: str) -> dict | None:
        s = self.sessions.get(session_id)
        if not s:
            return None
        if s["notes"]:
            s["notes"].pop()
        return _summary(s)

    async def log_scan(self, kind: str, result: dict[str, Any]) -> str:
        doc = {"_id": uuid.uuid4().hex[:12], "kind": kind, "result": result, "created_at": _now()}
        self.scans.append(doc)
        return doc["_id"]

    async def history(self, limit: int = 20) -> list[dict]:
        return [{"id": d["_id"], "kind": d["kind"], "result": d["result"], "created_at": d["created_at"]}
                for d in reversed(self.scans[-limit:])]


class MongoRepository:
    def __init__(self, url: str, db_name: str) -> None:
        from motor.motor_asyncio import AsyncIOMotorClient

        self.client = AsyncIOMotorClient(url, serverSelectionTimeoutMS=3000)
        self.db = self.client[db_name]

    async def init(self) -> None:
        await self.db.scans.create_index([("created_at", -1)])
        await self.db.scans.create_index("kind")

    async def create_session(self) -> dict:
        s = {"_id": uuid.uuid4().hex[:12], "created_at": _now(), "notes": []}
        await self.db.cash_sessions.insert_one(s)
        return _summary(s)

    async def get_session(self, session_id: str) -> dict | None:
        s = await self.db.cash_sessions.find_one({"_id": session_id})
        return _summary(s) if s else None

    async def add_note(self, session_id: str, denomination: int) -> dict | None:
        s = await self.db.cash_sessions.find_one_and_update(
            {"_id": session_id}, {"$push": {"notes": denomination}}, return_document=True)
        return _summary(s) if s else None

    async def undo_note(self, session_id: str) -> dict | None:
        s = await self.db.cash_sessions.find_one_and_update(
            {"_id": session_id}, {"$pop": {"notes": 1}}, return_document=True)
        return _summary(s) if s else None

    async def log_scan(self, kind: str, result: dict[str, Any]) -> str:
        doc = {"_id": uuid.uuid4().hex[:12], "kind": kind, "result": result, "created_at": _now()}
        await self.db.scans.insert_one(doc)
        return doc["_id"]

    async def history(self, limit: int = 20) -> list[dict]:
        cursor = self.db.scans.find().sort("created_at", -1).limit(limit)
        return [{"id": d["_id"], "kind": d["kind"], "result": d["result"], "created_at": d["created_at"]}
                async for d in cursor]
