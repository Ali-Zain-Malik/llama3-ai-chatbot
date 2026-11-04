import json as _json
import logging
import math
from datetime import datetime, timezone

import anyio
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse

from app.analytics.engine import compute_metrics_from_db
from app.auth.dependencies import get_current_user
from app.config import settings
from app.database import get_db
from app.models.chat import MESSAGES_COLLECTION, SESSIONS_COLLECTION, TOPICS_COLLECTION
from app.models.feedback import FEEDBACK_COLLECTION
from app.schemas.auth import UserPublic
from app.schemas.chat import (
    MessageOut,
    SendMessageRequest,
    SessionOut,
    TopicSummary,
    TopicTurnsPage,
    TurnOut,
)
from app.services.embedding_service import get_embedding
from app.services.llama_service import LlamaError, stream_chat_complete
from app.services.topic_service import (
    get_topic_summaries,
    persist_topic_resolution,
    resolve_topic,
    rollback_topic_resolution,
)
from app.services.vector_service import (
    delete_message_vectors,
    index_message,
    index_turn_pair,
    query_cross_session_context,
    query_relevant_context,
)
from app.utils.mongo import to_object_id as _oid

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chat", tags=["chat"])

BASE_SYSTEM_PROMPT = (
    "You are llama3-chatbot, a friendly, intelligent local AI assistant running on Ollama. "
    "Keep responses helpful, precise, and concise unless the user asks for depth."
)

SLIDING_WINDOW_MESSAGES = 6  # Last 3 Q&A turns kept in immediate chronological history


def _session_out(doc: dict, topics: list[TopicSummary] | None = None) -> SessionOut:
    """Topics always come from `session_topics` (via `get_topic_summaries`), never from the session document."""
    return SessionOut(
        id=str(doc["_id"]),
        title=doc["title"],
        status=doc.get("status", "active"),
        topic_label=doc.get("topic_label"),
        topics=topics or [],
        analytics_summary=doc.get("analytics_summary"),
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )


def _message_out(doc: dict) -> MessageOut:
    return MessageOut(
        id=str(doc["_id"]),
        session_id=str(doc["session_id"]),
        role=doc["role"],
        content=doc["content"],
        topic=doc.get("topic"),
        topic_id=str(doc["topic_id"]) if doc.get("topic_id") else None,
        turn_id=str(doc["turn_id"]) if doc.get("turn_id") else None,
        ts=doc["ts"],
        response_time_ms=doc.get("response_time_ms"),
    )


def _autotitle(content: str) -> str:
    line = content.strip().splitlines()[0] if content.strip() else "New chat"
    line = line.strip()
    return (line[:60] + "…") if len(line) > 60 else line or "New chat"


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
        "status": "active",
        "topic_label": None,
        "created_at": now,
        "updated_at": now,
    }
    result = await get_db()[SESSIONS_COLLECTION].insert_one(doc)
    doc["_id"] = result.inserted_id
    return _session_out(doc)


@router.get("/sessions", response_model=list[SessionOut])
async def list_sessions(user: UserPublic = Depends(get_current_user)) -> list[SessionOut]:
    db = get_db()
    u_oid = _oid(user.id)
    cursor = db[SESSIONS_COLLECTION].find({"user_id": u_oid}).sort("updated_at", -1)
    sessions = [doc async for doc in cursor]
    if not sessions:
        return []

    topics_by_session = await get_topic_summaries(db, u_oid, [s["_id"] for s in sessions])
    return [_session_out(s, topics_by_session.get(str(s["_id"]))) for s in sessions]


@router.get("/sessions/{session_id}/topics", response_model=list[TopicSummary])
async def list_session_topics(
    session_id: str,
    user: UserPublic = Depends(get_current_user),
) -> list[TopicSummary]:
    """Topics discussed in this session, most recently active first."""
    await _get_session_for_user(session_id, user.id)
    s_oid = _oid(session_id)
    by_session = await get_topic_summaries(get_db(), _oid(user.id), [s_oid])
    return by_session.get(str(s_oid), [])


@router.get("/sessions/{session_id}/topics/{topic_id}/turns", response_model=TopicTurnsPage)
async def get_topic_turns(
    session_id: str,
    topic_id: str,
    page: int = 1,
    page_size: int = 10,
    user: UserPublic = Depends(get_current_user),
) -> TopicTurnsPage:
    """Paginated Q&A turns of one topic within a session, oldest first (a turn is never split across pages)."""
    if page < 1:
        page = 1
    if page_size < 1 or page_size > 50:
        page_size = 10

    await _get_session_for_user(session_id, user.id)
    db = get_db()
    s_oid = _oid(session_id)
    u_oid = _oid(user.id)

    topic_doc = await db[TOPICS_COLLECTION].find_one(
        {"_id": _oid(topic_id, "topic_id"), "session_id": s_oid, "user_id": u_oid}
    )
    if topic_doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "topic not found in this session")

    # A completed turn = assistant reply carrying this topic and a turn_id
    turn_query: dict = {
        "session_id": s_oid,
        "user_id": u_oid,
        "role": "assistant",
        "topic_id": topic_doc["_id"],
        "turn_id": {"$ne": None},
    }

    stats = [
        row
        async for row in db[MESSAGES_COLLECTION].aggregate([
            {"$match": turn_query},
            {"$group": {"_id": None, "count": {"$sum": 1}, "last": {"$max": "$ts"}}},
        ])
    ]
    total_turns = stats[0]["count"] if stats else 0
    last_active_at = stats[0]["last"] if stats else None
    total_pages = max(1, math.ceil(total_turns / page_size))

    assistant_docs = [
        doc
        async for doc in db[MESSAGES_COLLECTION]
        .find(turn_query)
        .sort("ts", 1)
        .skip((page - 1) * page_size)
        .limit(page_size)
    ]

    user_by_turn: dict[str, dict] = {}
    turn_ids = [d["turn_id"] for d in assistant_docs]
    if turn_ids:
        async for u in db[MESSAGES_COLLECTION].find(
            {"session_id": s_oid, "user_id": u_oid, "role": "user", "turn_id": {"$in": turn_ids}}
        ):
            user_by_turn[str(u["turn_id"])] = u

    turns = [
        TurnOut(
            turn_id=str(a["turn_id"]),
            user_message=_message_out(user_by_turn[str(a["turn_id"])]),
            assistant_message=_message_out(a),
            ts=user_by_turn[str(a["turn_id"])]["ts"],
        )
        for a in assistant_docs
        if str(a["turn_id"]) in user_by_turn
    ]

    return TopicTurnsPage(
        topic=TopicSummary(
            id=str(topic_doc["_id"]),
            name=topic_doc["name"],
            turn_count=total_turns,
            last_active_at=last_active_at,
        ),
        page=page,
        page_size=page_size,
        total_turns=total_turns,
        total_pages=total_pages,
        turns=turns,
    )


@router.get("/sessions/{session_id}/messages", response_model=list[MessageOut])
async def list_messages(
    session_id: str,
    user: UserPublic = Depends(get_current_user),
) -> list[MessageOut]:
    await _get_session_for_user(session_id, user.id)
    cursor = (
        get_db()[MESSAGES_COLLECTION]
        .find({"session_id": _oid(session_id)})
        .sort("ts", 1)
    )
    return [_message_out(doc) async for doc in cursor]


@router.post("/sessions/{session_id}/terminate", response_model=SessionOut)
async def terminate_session(
    session_id: str,
    user: UserPublic = Depends(get_current_user),
) -> SessionOut:
    """Terminate the chat session and permanently store its analytics summary (FR22)."""
    session = await _get_session_for_user(session_id, user.id)
    db = get_db()
    s_oid = _oid(session_id)
    u_oid = _oid(user.id)

    # Gather messages and feedback for this session
    messages = [doc async for doc in db[MESSAGES_COLLECTION].find({"session_id": s_oid, "user_id": u_oid})]
    feedbacks = [doc async for doc in db[FEEDBACK_COLLECTION].find({"session_id": s_oid, "user_id": u_oid})]

    # Compute genuine metrics using the analytics engine (allow_baseline is strictly False!)
    metrics = compute_metrics_from_db([session], messages, feedbacks, allow_baseline=False)

    analytics_summary = {
        "terminated_at": datetime.now(timezone.utc).isoformat(),
        "total_turns": metrics["kpis"]["total_turns"],
        "overall_correctness_pct": metrics["kpis"]["overall_correctness_pct"],
        "avg_response_time_ms": metrics["kpis"]["avg_response_time_ms"],
        "avg_rating": metrics["kpis"]["avg_rating"],
        "topic_breakdown": {t: d["count"] for t, d in metrics["topics"].items() if d["count"] > 0},
        "phase_accuracies": {p: d["accuracy_pct"] for p, d in metrics["phases"].items() if d.get("accuracy_pct") is not None},
    }

    now = datetime.now(timezone.utc)
    update_doc = {
        "status": "terminated",
        "analytics_summary": analytics_summary,
        "updated_at": now,
    }

    await db[SESSIONS_COLLECTION].update_one({"_id": s_oid}, {"$set": update_doc})
    session.update(update_doc)
    topics_by_session = await get_topic_summaries(db, u_oid, [s_oid])
    return _session_out(session, topics_by_session.get(str(s_oid)))


@router.post("/sessions/{session_id}/messages")
async def send_message(
    session_id: str,
    payload: SendMessageRequest,
    user: UserPublic = Depends(get_current_user),
) -> StreamingResponse:
    session = await _get_session_for_user(session_id, user.id)
    if session.get("status") == "terminated":
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "This chat session has been terminated and cannot receive new messages.",
        )
    db = get_db()
    u_oid = _oid(user.id)
    now = datetime.now(timezone.utc)

    # The previous turn's topic: used for the provisional label and to inherit on greetings / short follow-ups
    last_msg = await db[MESSAGES_COLLECTION].find_one(
        {"session_id": session["_id"], "role": "assistant", "topic_id": {"$ne": None}},
        sort=[("ts", -1)],
    )
    last_topic_doc = None
    if last_msg:
        last_topic_doc = await db[TOPICS_COLLECTION].find_one({"_id": last_msg["topic_id"], "user_id": u_oid})

    # 1. Generate dense vector embedding via Ollama nomic-embed-text
    user_embedding: list[float] | None = None
    try:
        user_embedding = await get_embedding(payload.content)
    except Exception as exc:
        logger.warning("Could not generate vector embedding for incoming prompt: %s", exc)

    # 2. Fetch existing session messages for the sliding window
    prior_docs = [
        doc async for doc in db[MESSAGES_COLLECTION].find({"session_id": session["_id"]}).sort("ts", 1)
    ]
    recent_window = prior_docs[-SLIDING_WINDOW_MESSAGES:]
    recent_window_ids = [str(m["_id"]) for m in recent_window]

    # 3. Store user message with its turn_id and a provisional topic (final topic is set after the reply)
    turn_id = ObjectId()
    user_msg: dict = {
        "session_id": session["_id"],
        "user_id": u_oid,
        "role": "user",
        "content": payload.content,
        "topic": last_topic_doc["name"] if last_topic_doc else "General > Discussion",
        "topic_id": last_topic_doc["_id"] if last_topic_doc else None,
        "turn_id": turn_id,
        "ts": now,
    }
    user_msg_result = await db[MESSAGES_COLLECTION].insert_one(user_msg)
    user_msg["_id"] = user_msg_result.inserted_id

    is_first_message = session.get("title") in (None, "", "New chat")

    # 4. Query ChromaDB for long-term context (excluding recent sliding window to prevent duplication)
    relevant_context: list[dict] = []
    cross_session_context: list[dict] = []
    if user_embedding is not None:
        exclude_ids = recent_window_ids + [str(user_msg["_id"])]
        try:
            if len(prior_docs) > SLIDING_WINDOW_MESSAGES:
                relevant_context = await query_relevant_context(
                    user_id=user.id,
                    session_id=session_id,
                    query_embedding=user_embedding,
                    top_k=settings.rag_top_k,
                    similarity_threshold=settings.rag_similarity_threshold,
                    exclude_message_ids=exclude_ids,
                )
            cross_session_context = await query_cross_session_context(
                user_id=user.id,
                current_session_id=session_id,
                query_embedding=user_embedding,
                top_k=2,
                similarity_threshold=0.48,
            )
        except Exception as exc:
            logger.warning("Vector retrieval query encountered an error: %s", exc)

    # 5. Construct enriched system prompt with the ongoing topic, within-session RAG, and cross-session memory
    system_prompt = BASE_SYSTEM_PROMPT
    if last_topic_doc:
        system_prompt += f"\nOngoing conversation topic: {last_topic_doc['name']}."

    if relevant_context:
        context_snippets = [
            f"- [{c.get('role', 'user').capitalize()} on '{c.get('topic', 'General > Discussion')}']: {c['content'][:300]}"
            for c in relevant_context
        ]
        system_prompt += (
            "\n\n[Relevant context retrieved from earlier in this conversation]:\n"
            + "\n".join(context_snippets)
        )

    if cross_session_context:
        cross_snippets = [
            f"- [Past chat on '{c.get('topic', 'General > Discussion')}']: {c['content'][:300]}"
            for c in cross_session_context
        ]
        system_prompt += (
            "\n\n[Relevant memory recalled from the user's previous chat sessions]:\n"
            + "\n".join(cross_snippets)
        )

    # 6. Build Sliding-Window message history + current user prompt for LLaMA 3
    history = [{"role": "system", "content": system_prompt}]
    for m in recent_window:
        history.append({"role": m["role"], "content": m["content"]})
    history.append({"role": "user", "content": payload.content})

    async def event_stream():
        completed = False
        assistant_msg_id = None
        resolution = None

        async def _cleanup_incomplete_turn() -> None:
            """Remove everything this turn wrote so a failed or aborted request leaves no trace."""
            try:
                await rollback_topic_resolution(db, resolution)
                await db[MESSAGES_COLLECTION].delete_one({"_id": user_msg["_id"]})
                ids_to_clean = [str(user_msg["_id"])]
                if assistant_msg_id:
                    await db[MESSAGES_COLLECTION].delete_one({"_id": assistant_msg_id})
                    ids_to_clean.append(str(assistant_msg_id))
                await delete_message_vectors(ids_to_clean)
            except Exception as cleanup_err:
                logger.error("Error cleaning up aborted message records: %s", cleanup_err)

        try:
            full_reply: list[str] = []
            async for token in stream_chat_complete(history):
                full_reply.append(token)
                yield f"data: {_json.dumps({'t': token})}\n\n"

            reply_ts = datetime.now(timezone.utc)
            response_time_ms = int((reply_ts - now).total_seconds() * 1000)
            content = "".join(full_reply)

            # 7. Decide the topic (reads only), then save the reply, then persist the topic
            resolution = await resolve_topic(
                db=db,
                user_id=u_oid,
                session_id=session["_id"],
                user_text=payload.content,
                user_embedding=user_embedding,
                last_topic_doc=last_topic_doc,
                assistant_reply=content[:250],
            )
            current_topic = resolution["topic"]["name"]

            assistant_msg: dict = {
                "session_id": session["_id"],
                "user_id": u_oid,
                "role": "assistant",
                "content": content,
                "topic": current_topic,
                "topic_id": resolution["topic"]["_id"],
                "turn_id": turn_id,
                "ts": reply_ts,
                "response_time_ms": response_time_ms,
            }
            result = await db[MESSAGES_COLLECTION].insert_one(assistant_msg)
            assistant_msg["_id"] = result.inserted_id
            assistant_msg_id = assistant_msg["_id"]

            await persist_topic_resolution(db, resolution)
            # A duplicate-key race can swap in an existing topic; keep messages pointing at the stored one
            current_topic_doc = resolution["topic"]
            current_topic = current_topic_doc["name"]
            current_topic_id = current_topic_doc["_id"]
            assistant_msg["topic"], assistant_msg["topic_id"] = current_topic, current_topic_id
            await db[MESSAGES_COLLECTION].update_one(
                {"_id": assistant_msg_id},
                {"$set": {"topic": current_topic, "topic_id": current_topic_id}},
            )

            # 8. Final topic on the user message
            await db[MESSAGES_COLLECTION].update_one(
                {"_id": user_msg["_id"]},
                {"$set": {"topic": current_topic, "topic_id": current_topic_id}},
            )
            user_msg["topic"], user_msg["topic_id"] = current_topic, current_topic_id

            # 9. Topic list with derived turn counts, then the session document
            topic_summaries = (await get_topic_summaries(db, u_oid, [session["_id"]])).get(
                str(session["_id"]), []
            )
            session_update: dict = {
                "updated_at": reply_ts,
                "title": _autotitle(payload.content) if is_first_message else session["title"],
                "topic_label": current_topic,
            }
            await db[SESSIONS_COLLECTION].update_one(
                {"_id": session["_id"]},
                {"$set": session_update},
            )
            session.update(session_update)

            # 10. Index individual messages AND combined turn pair into ChromaDB
            try:
                await index_message(
                    user_id=user.id,
                    session_id=str(session["_id"]),
                    message_id=str(user_msg["_id"]),
                    role="user",
                    content=user_msg["content"],
                    topic=current_topic,
                    timestamp=now.isoformat(),
                    embedding=user_embedding,
                )
                await index_message(
                    user_id=user.id,
                    session_id=str(session["_id"]),
                    message_id=str(assistant_msg["_id"]),
                    role="assistant",
                    content=assistant_msg["content"],
                    topic=current_topic,
                    timestamp=reply_ts.isoformat(),
                )
                await index_turn_pair(
                    user_id=user.id,
                    session_id=str(session["_id"]),
                    user_message_id=str(user_msg["_id"]),
                    assistant_message_id=str(assistant_msg["_id"]),
                    user_content=user_msg["content"],
                    assistant_content=assistant_msg["content"],
                    topic=current_topic,
                    timestamp=reply_ts.isoformat(),
                )
            except Exception as exc:
                logger.error("Failed to index message pair in ChromaDB: %s", exc)

            final = _json.dumps({
                "done": True,
                "user_message": _message_out(user_msg).model_dump(mode="json"),
                "assistant_message": _message_out(assistant_msg).model_dump(mode="json"),
                "session": _session_out(session, topic_summaries).model_dump(mode="json"),
            })
            completed = True
            yield f"data: {final}\n\n"

        except LlamaError as exc:
            logger.exception("Ollama streaming failed: %s", exc)
            yield f"data: {_json.dumps({'error': str(exc)})}\n\n"
        except Exception as exc:
            logger.exception("send_message failed unexpectedly: %s", exc)
            yield f"data: {_json.dumps({'error': 'An internal error occurred while processing the reply'})}\n\n"
        finally:
            if not completed:
                logger.warning("Streaming did not complete. Cleaning up incomplete message records...")
                # Shielded so the cleanup still runs when the client disconnects and the request is cancelled
                with anyio.CancelScope(shield=True):
                    await _cleanup_incomplete_turn()

    return StreamingResponse(event_stream(), media_type="text/event-stream")
