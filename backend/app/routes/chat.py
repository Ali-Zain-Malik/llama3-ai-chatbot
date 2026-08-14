import json as _json
import logging
from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models.chat import MESSAGES_COLLECTION, SESSIONS_COLLECTION
from app.schemas.auth import UserPublic
from app.schemas.chat import (
    MessageOut,
    SendMessageRequest,
    SessionOut,
)
from app.services.llama_service import LlamaError, stream_chat_complete

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chat", tags=["chat"])

SYSTEM_PROMPT = (
    "You are llama3-chatbot, a friendly local AI assistant running on Ollama. "
    "Keep responses concise unless the user asks for depth."
)

_TOPIC_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Coding": ("code", "function", "class", "python", "javascript", "bug", "error",
               "algorithm", "program", "script", "api", "database", "sql", "html", "css"),
    "Math": ("math", "calculat", "equation", "algebra", "geometry", "statistics", "probability"),
    "Science": ("science", "physics", "chemistry", "biology", "quantum", "molecule"),
    "Writing": ("write", "essay", "story", "poem", "summar", "draft", "grammar"),
}


def _oid(value: str) -> ObjectId:
    try:
        return ObjectId(value)
    except InvalidId as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid id") from exc


def _session_out(doc: dict) -> SessionOut:
    return SessionOut(
        id=str(doc["_id"]),
        title=doc["title"],
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )


def _message_out(doc: dict) -> MessageOut:
    return MessageOut(
        id=str(doc["_id"]),
        session_id=str(doc["session_id"]),
        role=doc["role"],
        content=doc["content"],
        ts=doc["ts"],
        response_time_ms=doc.get("response_time_ms"),
    )


def _autotitle(content: str) -> str:
    line = content.strip().splitlines()[0] if content.strip() else "New chat"
    line = line.strip()
    return (line[:60] + "…") if len(line) > 60 else line or "New chat"


def _label_topic(text: str) -> str:
    t = text.lower()
    for label, keywords in _TOPIC_KEYWORDS.items():
        if any(k in t for k in keywords):
            return label
    return "General"


async def _get_session_for_user(session_id: str, user_id: str) -> dict:
    db = get_db()
    doc = await db[SESSIONS_COLLECTION].find_one({"_id": _oid(session_id), "user_id": _oid(user_id)})
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "session not found")
    return doc


@router.post("/sessions", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
async def create_session(user: UserPublic = Depends(get_current_user)) -> SessionOut:
    now = datetime.now(timezone.utc)
    doc = {
        "user_id": _oid(user.id),
        "title": "New chat",
        "created_at": now,
        "updated_at": now,
    }
    result = await get_db()[SESSIONS_COLLECTION].insert_one(doc)
    doc["_id"] = result.inserted_id
    return _session_out(doc)


@router.get("/sessions", response_model=list[SessionOut])
async def list_sessions(user: UserPublic = Depends(get_current_user)) -> list[SessionOut]:
    cursor = (
        get_db()[SESSIONS_COLLECTION]
        .find({"user_id": _oid(user.id)})
        .sort("updated_at", -1)
    )
    return [_session_out(doc) async for doc in cursor]


@router.get("/sessions/{session_id}/messages", response_model=list[MessageOut])
async def list_messages(
    session_id: str, user: UserPublic = Depends(get_current_user)
) -> list[MessageOut]:
    await _get_session_for_user(session_id, user.id)
    cursor = (
        get_db()[MESSAGES_COLLECTION]
        .find({"session_id": _oid(session_id)})
        .sort("ts", 1)
    )
    return [_message_out(doc) async for doc in cursor]


@router.post("/sessions/{session_id}/messages")
async def send_message(
    session_id: str,
    payload: SendMessageRequest,
    user: UserPublic = Depends(get_current_user),
) -> StreamingResponse:
    session = await _get_session_for_user(session_id, user.id)
    db = get_db()
    now = datetime.now(timezone.utc)

    user_msg: dict = {
        "session_id": session["_id"],
        "user_id": _oid(user.id),
        "role": "user",
        "content": payload.content,
        "ts": now,
    }
    user_msg_result = await db[MESSAGES_COLLECTION].insert_one(user_msg)
    user_msg["_id"] = user_msg_result.inserted_id

    is_first_message = session.get("title") in (None, "", "New chat")
    if is_first_message:
        session["title"] = _autotitle(payload.content)
        session["topic_label"] = _label_topic(payload.content)

    cursor = db[MESSAGES_COLLECTION].find({"session_id": session["_id"]}).sort("ts", 1)
    history = [{"role": "system", "content": SYSTEM_PROMPT}]
    async for m in cursor:
        history.append({"role": m["role"], "content": m["content"]})

    async def event_stream():
        full_reply: list[str] = []
        try:
            async for token in stream_chat_complete(history):
                full_reply.append(token)
                yield f"data: {_json.dumps({'t': token})}\n\n"
        except LlamaError as exc:
            logger.exception("Ollama streaming failed")
            await db[MESSAGES_COLLECTION].delete_one({"_id": user_msg["_id"]})
            yield f"data: {_json.dumps({'error': str(exc)})}\n\n"
            return

        reply_ts = datetime.now(timezone.utc)
        response_time_ms = int((reply_ts - now).total_seconds() * 1000)
        content = "".join(full_reply)

        assistant_msg: dict = {
            "session_id": session["_id"],
            "user_id": _oid(user.id),
            "role": "assistant",
            "content": content,
            "ts": reply_ts,
            "response_time_ms": response_time_ms,
        }
        result = await db[MESSAGES_COLLECTION].insert_one(assistant_msg)
        assistant_msg["_id"] = result.inserted_id

        session_update: dict = {"updated_at": reply_ts, "title": session["title"]}
        if is_first_message:
            session_update["topic_label"] = session["topic_label"]
        await db[SESSIONS_COLLECTION].update_one(
            {"_id": session["_id"]},
            {"$set": session_update},
        )
        session["updated_at"] = reply_ts

        final = _json.dumps({
            "done": True,
            "user_message": _message_out(user_msg).model_dump(mode="json"),
            "assistant_message": _message_out(assistant_msg).model_dump(mode="json"),
            "session": _session_out(session).model_dump(mode="json"),
        })
        yield f"data: {final}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
