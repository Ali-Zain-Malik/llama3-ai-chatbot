import json as _json
import logging
from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse

from app.analytics.engine import compute_metrics_from_db
from app.auth.dependencies import get_current_user
from app.config import settings
from app.database import get_db
from app.models.chat import MESSAGES_COLLECTION, SESSIONS_COLLECTION
from app.models.feedback import FEEDBACK_COLLECTION
from app.schemas.auth import UserPublic
from app.schemas.chat import (
    MessageOut,
    SendMessageRequest,
    SessionOut,
)
from app.services.embedding_service import get_embedding
from app.services.llama_service import LlamaError, stream_chat_complete
from app.services.vector_service import (
    classify_topic,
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


def _session_out(doc: dict) -> SessionOut:
    return SessionOut(
        id=str(doc["_id"]),
        title=doc["title"],
        status=doc.get("status", "active"),
        topic_label=doc.get("topic_label"),
        topics=doc.get("topics", []),
        topic_groups=[
            {
                "topic": g.get("topic", "General > Discussion"),
                "message_ids": [str(m) for m in g.get("message_ids", [])],
                "count": g.get("count", len(g.get("message_ids", []))),
                "updated_at": g.get("updated_at"),
            }
            for g in doc.get("topic_groups", [])
        ],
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
        "topics": [],
        "topic_groups": [],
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
    session_id: str,
    topic: str | None = None,
    user: UserPublic = Depends(get_current_user),
) -> list[MessageOut]:
    await _get_session_for_user(session_id, user.id)
    query: dict = {"session_id": _oid(session_id)}
    if topic:
        query["topic"] = topic
    cursor = (
        get_db()[MESSAGES_COLLECTION]
        .find(query)
        .sort("ts", 1)
    )
    return [_message_out(doc) async for doc in cursor]


@router.get("/sessions/{session_id}/topic-groups")
async def get_session_topic_groups(
    session_id: str, user: UserPublic = Depends(get_current_user)
) -> dict:
    """Retrieve messages in a conversation grouped by their classified hierarchical topic."""
    session = await _get_session_for_user(session_id, user.id)
    db = get_db()
    cursor = db[MESSAGES_COLLECTION].find({"session_id": _oid(session_id)}).sort("ts", 1)

    groups_map: dict[str, list[dict]] = {}
    async for m in cursor:
        topic_name = m.get("topic") or "General > Discussion"
        if topic_name not in groups_map:
            groups_map[topic_name] = []
        groups_map[topic_name].append(_message_out(m).model_dump(mode="json"))

    return {
        "session_id": session_id,
        "active_topic": session.get("topic_label"),
        "topics": session.get("topics", list(groups_map.keys())),
        "groups": [
            {
                "topic": topic_name,
                "count": len(msgs),
                "messages": msgs,
            }
            for topic_name, msgs in groups_map.items()
        ],
    }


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
    return _session_out(session)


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
    now = datetime.now(timezone.utc)

    # Determine if the user explicitly selected a topic filter in the UI
    selected_topic = (payload.active_topic or "").strip() or None
    active_topic = selected_topic or session.get("topic_label")

    # 1. Generate dense vector embedding via Ollama nomic-embed-text
    user_embedding: list[float] | None = None
    try:
        user_embedding = await get_embedding(payload.content)
    except Exception as exc:
        logger.warning("Could not generate vector embedding for incoming prompt: %s", exc)

    # 2. Fetch existing session messages (scoped to selected_topic if topic filter is active)
    history_query: dict = {"session_id": session["_id"]}
    if selected_topic:
        history_query["topic"] = selected_topic

    prior_docs = [
        doc async for doc in db[MESSAGES_COLLECTION].find(history_query).sort("ts", 1)
    ]
    recent_window = prior_docs[-SLIDING_WINDOW_MESSAGES:]
    recent_window_ids = [str(m["_id"]) for m in recent_window]

    # 3. Store user message in MongoDB (initial topic set to active_topic, refined post-stream)
    user_msg: dict = {
        "session_id": session["_id"],
        "user_id": _oid(user.id),
        "role": "user",
        "content": payload.content,
        "topic": active_topic or "General > Discussion",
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
            if len(prior_docs) > SLIDING_WINDOW_MESSAGES or selected_topic:
                relevant_context = await query_relevant_context(
                    user_id=user.id,
                    session_id=session_id,
                    query_embedding=user_embedding,
                    top_k=settings.rag_top_k,
                    similarity_threshold=settings.rag_similarity_threshold,
                    exclude_message_ids=exclude_ids,
                    topic_filter=selected_topic,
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

    # 5. Construct enriched system prompt with active topic, within-session RAG, and cross-session memory
    system_prompt = BASE_SYSTEM_PROMPT
    if selected_topic:
        system_prompt += (
            f"\nActive Topic Filter: '{selected_topic}'. "
            "The user is viewing and continuing the conversation specifically within this topic context."
        )
    elif active_topic:
        system_prompt += f"\nOngoing conversation topic: {active_topic}."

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
        try:
            full_reply: list[str] = []
            async for token in stream_chat_complete(history):
                full_reply.append(token)
                yield f"data: {_json.dumps({'t': token})}\n\n"

            reply_ts = datetime.now(timezone.utc)
            response_time_ms = int((reply_ts - now).total_seconds() * 1000)
            content = "".join(full_reply)

            # 7. Context-aware two-tiered topic classification + vector semantic clustering
            existing_topics: list[str] = session.get("topics") or []
            current_topic = await classify_topic(
                text=payload.content,
                existing_topics=existing_topics,
                assistant_reply=content[:250],
                active_topic=active_topic,
            )

            # 8. Update user message topic in MongoDB
            await db[MESSAGES_COLLECTION].update_one(
                {"_id": user_msg["_id"]},
                {"$set": {"topic": current_topic}},
            )
            user_msg["topic"] = current_topic

            # 9. Persist assistant message in MongoDB with topic and latency
            assistant_msg: dict = {
                "session_id": session["_id"],
                "user_id": _oid(user.id),
                "role": "assistant",
                "content": content,
                "topic": current_topic,
                "ts": reply_ts,
                "response_time_ms": response_time_ms,
            }
            result = await db[MESSAGES_COLLECTION].insert_one(assistant_msg)
            assistant_msg["_id"] = result.inserted_id
            assistant_msg_id = assistant_msg["_id"]

            # 10. Update topic groups on session document
            topic_groups: list[dict] = session.get("topic_groups") or []
            group_found = False
            for g in topic_groups:
                if g.get("topic") == current_topic:
                    g["message_ids"] = g.get("message_ids", []) + [user_msg["_id"], assistant_msg["_id"]]
                    g["count"] = len(g["message_ids"])
                    g["updated_at"] = reply_ts
                    group_found = True
                    break
            if not group_found:
                topic_groups.append({
                    "topic": current_topic,
                    "message_ids": [user_msg["_id"], assistant_msg["_id"]],
                    "count": 2,
                    "created_at": reply_ts,
                    "updated_at": reply_ts,
                })

            updated_topics = list(dict.fromkeys(existing_topics + [current_topic]))

            session_update: dict = {
                "updated_at": reply_ts,
                "title": _autotitle(payload.content) if is_first_message else session["title"],
                "topic_label": current_topic,
                "topics": updated_topics,
                "topic_groups": topic_groups,
            }
            await db[SESSIONS_COLLECTION].update_one(
                {"_id": session["_id"]},
                {"$set": session_update},
            )
            session.update(session_update)

            # 11. Index individual messages AND combined turn pair into ChromaDB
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
                "session": _session_out(session).model_dump(mode="json"),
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
            # Clean up dangling user or assistant messages if streaming failed or connection aborted (Item 6 & 17)
            if not completed:
                logger.warning("Streaming did not complete. Cleaning up incomplete message records...")
                try:
                    await db[MESSAGES_COLLECTION].delete_one({"_id": user_msg["_id"]})
                    ids_to_clean = [str(user_msg["_id"])]
                    if assistant_msg_id:
                        await db[MESSAGES_COLLECTION].delete_one({"_id": assistant_msg_id})
                        ids_to_clean.append(str(assistant_msg_id))
                    await delete_message_vectors(ids_to_clean)
                except Exception as cleanup_err:
                    logger.error("Error cleaning up aborted message records: %s", cleanup_err)

    return StreamingResponse(event_stream(), media_type="text/event-stream")
