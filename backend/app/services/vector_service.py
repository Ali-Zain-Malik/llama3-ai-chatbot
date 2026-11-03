import asyncio
import logging
import re
from pathlib import Path
from typing import Any

import httpx
import numpy as np

from app.config import settings
from app.services.embedding_service import chunk_text, get_embedding

logger = logging.getLogger(__name__)

_client: Any = None
_collection: Any = None

# In-memory cache for topic string vector embeddings to accelerate post-stream processing (FR15)
_TOPIC_EMB_CACHE: dict[str, list[float]] = {}


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Calculate the cosine similarity between two float vectors in [-1.0, 1.0]."""
    a = np.array(vec_a, dtype=np.float32)
    b = np.array(vec_b, dtype=np.float32)
    denom = np.linalg.norm(a) * np.linalg.norm(b)
    if denom == 0:
        return 0.0
    return float(np.dot(a, b) / denom)


def _get_persist_directory() -> Path:
    """Resolve the ChromaDB local persistence directory."""
    base = Path(__file__).resolve().parents[2]
    persist_path = base / settings.chroma_persist_dir
    persist_path.mkdir(parents=True, exist_ok=True)
    return persist_path


async def init_vector_db() -> None:
    """Initialize ChromaDB embedded client and ensure the 'chat_messages' collection exists."""
    global _client, _collection

    try:
        import chromadb
    except ImportError as exc:
        logger.error("chromadb is not installed: %s", exc)
        return

    persist_dir = str(_get_persist_directory())
    logger.info("Initializing ChromaDB persistent client at %s", persist_dir)

    def _init_chroma():
        client = chromadb.PersistentClient(path=persist_dir)
        collection = client.get_or_create_collection(
            name="chat_messages",
            metadata={"hnsw:space": "cosine"},
        )
        return client, collection

    _client, _collection = await asyncio.to_thread(_init_chroma)
    count = await asyncio.to_thread(_collection.count)
    logger.info("ChromaDB collection 'chat_messages' ready (current count: %d)", count)


def _normalize_hierarchy_label(raw: str) -> str:
    """Normalize an AI topic output into a clean 'Category > Subcategory' two-tiered label."""
    first_line = raw.strip().splitlines()[0] if raw.strip() else ""
    normalized = re.sub(r"\s*(?:->|›|»|/|:|—|--)\s*", " > ", first_line)
    clean = re.sub(r"[^A-Za-z0-9\s#+\-&>]", "", normalized).strip()
    if ">" in clean:
        parts = [p.strip().title() for p in clean.split(">") if p.strip()]
        if len(parts) >= 2:
            tier1 = " ".join(parts[0].split()[:2])
            tier2 = " ".join(parts[1].split()[:3])
            return f"{tier1} > {tier2}"
        if len(parts) == 1:
            return f"General > {parts[0]}"
    words = clean.title().split()
    if not words:
        return "General > Discussion"
    return f"General > {' '.join(words[:3])}"


def _heuristic_fallback(text: str, active_topic: str | None = None) -> str:
    """Fallback to extract significant subject words or preserve active topic if LLM fails."""
    if active_topic and active_topic != "General" and len(text.strip().split()) <= 6:
        return active_topic
    cleaned = re.sub(
        r"^(can you|please|what is|what are|what about|how do|how to|how was|who is|who was|who won|when did|where is|explain|tell me about|why is)\s+",
        "",
        text.strip(),
        flags=re.IGNORECASE,
    )
    stop_words = {
        "the", "and", "for", "with", "that", "this", "from", "into",
        "about", "how", "what", "who", "was", "were", "did",
    }
    words = [
        w.capitalize()
        for w in re.findall(r"[A-Za-z0-9#+]+", cleaned)
        if len(w) > 2 and w.lower() not in stop_words
    ]
    if words:
        return f"General > {' '.join(words[:2])}"
    return active_topic or "General > Discussion"


async def extract_ai_topic(
    prompt: str,
    assistant_reply: str = "",
    active_topic: str | None = None,
) -> str:
    """Use Ollama LLaMA 3 to extract a context-aware two-tiered hierarchy topic ('Category > Subcategory')."""
    url = f"{settings.ollama_url.rstrip('/')}/api/chat"
    active_hint = ""
    if active_topic and active_topic not in ("General", "General > Discussion"):
        active_hint = (
            f"The current active topic of conversation is '{active_topic}'. "
            f"IMPORTANT: If the user's message is a follow-up question, uses pronouns or brief references "
            f"(e.g. 'What about 2011?', 'Tell me more', 'How does it work?', 'Give an example'), "
            f"or continues within the same subject, you MUST output '{active_topic}' verbatim. "
            f"Only output a new topic if the user clearly switched to a completely different subject.\n"
        )

    system_msg = (
        "You are an expert hierarchical topic classifier. Classify the inquiry into a two-tiered hierarchy "
        "formatted strictly as 'Category > Subcategory' (1 to 2 words per tier).\n"
        "Examples:\n"
        "- 'Sports > Cricket'\n"
        "- 'Programming > Python'\n"
        "- 'Cooking > Baking'\n"
        "- 'Science > Astrophysics'\n"
        "- 'Finance > Stock Market'\n"
        "- 'History > World War II'\n"
        f"{active_hint}"
        "Output ONLY 'Category > Subcategory' with no quotes, periods, or extra commentary."
    )
    user_content = f"User prompt: {prompt[:350]}"
    if active_topic and active_topic not in ("General", "General > Discussion"):
        user_content = f"Previous active topic: {active_topic}\n" + user_content
    if assistant_reply:
        user_content += f"\nAssistant response context: {assistant_reply[:180]}"

    payload = {
        "model": settings.ollama_model,
        "messages": [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_content},
        ],
        "stream": False,
        "options": {
            "temperature": 0.0,
            "num_predict": 16,
        },
    }
    # 12s read timeout prevents delaying the SSE done event on slow LLM instances (Item 5)
    timeout = httpx.Timeout(connect=3.0, read=12.0, write=5.0, pool=3.0)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code == 200:
                raw = resp.json().get("message", {}).get("content", "").strip()
                if raw:
                    formatted = _normalize_hierarchy_label(raw)
                    if 3 <= len(formatted) <= 50:
                        return formatted
    except Exception as exc:
        logger.warning("Dynamic AI topic extraction timed out or failed (%s), using fallback", exc)

    return _heuristic_fallback(prompt, active_topic=active_topic)


async def _get_cached_topic_embedding(topic: str) -> list[float]:
    """Retrieve or compute a cached vector embedding for a topic label."""
    norm = topic.strip()
    if norm in _TOPIC_EMB_CACHE:
        return _TOPIC_EMB_CACHE[norm]
    emb = await get_embedding(norm)
    _TOPIC_EMB_CACHE[norm] = emb
    return emb


async def cluster_or_reuse_topic(
    candidate_topic: str,
    existing_topics: list[str],
    similarity_threshold: float = 0.76,
) -> str:
    """Use vector embeddings (nomic-embed-text) to cluster candidate topic with existing topics in the session."""
    if not existing_topics or not candidate_topic:
        return candidate_topic or "General > Discussion"

    cand_norm = candidate_topic.strip().lower()
    cand_sub = cand_norm.split(">")[-1].strip()

    for existing in existing_topics:
        ex_norm = existing.strip().lower()
        ex_sub = ex_norm.split(">")[-1].strip()
        if cand_norm == ex_norm or (cand_sub and cand_sub == ex_sub):
            return existing

    try:
        cand_emb = await _get_cached_topic_embedding(candidate_topic)
        best_topic = candidate_topic
        highest_sim = -1.0

        cand_cat = cand_norm.split(">")[0].strip() if ">" in cand_norm else ""

        for existing in existing_topics:
            existing_emb = await _get_cached_topic_embedding(existing)
            sim = _cosine_similarity(cand_emb, existing_emb)
            ex_cat = existing.lower().split(">")[0].strip() if ">" in existing else ""
            effective_sim = sim + (0.04 if cand_cat and cand_cat == ex_cat else 0.0)
            if effective_sim > highest_sim:
                highest_sim = effective_sim
                best_topic = existing

        if highest_sim >= similarity_threshold:
            logger.info(
                "Vector clustering: candidate '%s' clustered into existing topic '%s' (similarity: %.3f)",
                candidate_topic,
                best_topic,
                highest_sim,
            )
            return best_topic
    except Exception as exc:
        logger.warning("Vector clustering failed (%s), returning candidate topic", exc)

    return candidate_topic


async def classify_topic(
    text: str,
    existing_topics: list[str] | None = None,
    assistant_reply: str = "",
    active_topic: str | None = None,
) -> str:
    """Classify the topic of a conversation turn using context-aware AI extraction + vector clustering."""
    clean = text.strip()
    if not clean:
        return active_topic or "General > Discussion"

    raw_topic = await extract_ai_topic(
        clean,
        assistant_reply=assistant_reply,
        active_topic=active_topic,
    )

    final_topic = await cluster_or_reuse_topic(
        candidate_topic=raw_topic,
        existing_topics=existing_topics or [],
    )
    return final_topic


async def index_message(
    user_id: str,
    session_id: str,
    message_id: str,
    role: str,
    content: str,
    topic: str,
    timestamp: str,
    embedding: list[float] | None = None,
) -> None:
    """Upsert a message (with automatic semantic chunking for long texts) into ChromaDB non-blockingly."""
    global _collection
    if _collection is None:
        logger.warning("ChromaDB collection is not initialized; skipping indexing of message %s", message_id)
        return

    clean_content = content.strip()
    if not clean_content:
        return

    chunks = chunk_text(clean_content, max_chars=1200, overlap=150)
    if not chunks:
        return

    ids: list[str] = []
    embeddings: list[list[float]] = []
    documents: list[str] = []
    metadatas: list[dict[str, Any]] = []

    for idx, chunk in enumerate(chunks):
        chunk_id = str(message_id) if idx == 0 else f"{message_id}#chunk{idx}"
        try:
            chunk_emb = (
                embedding
                if (idx == 0 and len(chunks) == 1 and embedding is not None)
                else await get_embedding(chunk)
            )
        except Exception as exc:
            logger.warning("Could not generate embedding for chunk %s: %s", chunk_id, exc)
            continue

        ids.append(chunk_id)
        embeddings.append(chunk_emb)
        documents.append(chunk)
        metadatas.append(
            {
                "user_id": str(user_id),
                "session_id": str(session_id),
                "message_id": str(message_id),
                "parent_message_id": str(message_id),
                "chunk_index": idx,
                "role": role,
                "topic": topic,
                "timestamp": timestamp,
            }
        )

    if not ids:
        return

    try:
        await asyncio.to_thread(
            _collection.upsert,
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )
        logger.debug("Indexed message %s (%d chunks) into ChromaDB (role=%s, topic=%s)", message_id, len(ids), role, topic)
    except Exception as exc:
        logger.error("Failed to index message %s into ChromaDB: %s", message_id, exc)


async def index_turn_pair(
    user_id: str,
    session_id: str,
    user_message_id: str,
    assistant_message_id: str,
    user_content: str,
    assistant_content: str,
    topic: str,
    timestamp: str,
) -> None:
    """Index a combined Q&A turn pair into ChromaDB non-blockingly."""
    global _collection
    if _collection is None:
        return

    u_clean = user_content.strip()
    a_clean = assistant_content.strip()
    if not u_clean or not a_clean:
        return

    combined_doc = f"Question: {u_clean[:600]}\nAnswer: {a_clean[:1000]}"
    pair_id = f"pair:{user_message_id}:{assistant_message_id}"

    try:
        emb = await get_embedding(combined_doc)
        await asyncio.to_thread(
            _collection.upsert,
            ids=[pair_id],
            embeddings=[emb],
            documents=[combined_doc],
            metadatas=[
                {
                    "user_id": str(user_id),
                    "session_id": str(session_id),
                    "message_id": str(assistant_message_id),
                    "parent_message_id": str(assistant_message_id),
                    "user_message_id": str(user_message_id),
                    "role": "turn_pair",
                    "topic": topic,
                    "timestamp": timestamp,
                }
            ],
        )
    except Exception as exc:
        logger.warning("Failed to index turn pair %s: %s", pair_id, exc)


async def delete_message_vectors(message_ids: list[str]) -> None:
    """Safely purge vectors associated with message IDs from ChromaDB non-blockingly (Item 17)."""
    global _collection
    if _collection is None or not message_ids:
        return

    for mid in message_ids:
        try:
            await asyncio.to_thread(_collection.delete, where={"parent_message_id": str(mid)})
        except Exception as exc:
            logger.debug("Vector deletion by parent_message_id %s skipped/failed: %s", mid, exc)
        try:
            await asyncio.to_thread(_collection.delete, where={"user_message_id": str(mid)})
        except Exception as exc:
            logger.debug("Vector deletion by user_message_id %s skipped/failed: %s", mid, exc)


async def query_relevant_context(
    user_id: str,
    session_id: str,
    query_embedding: list[float],
    top_k: int = 3,
    similarity_threshold: float = 0.40,
    exclude_message_ids: list[str] | None = None,
    topic_filter: str | None = None,
) -> list[dict[str, Any]]:
    """Query ChromaDB for semantically relevant past messages/turns within this session non-blockingly."""
    global _collection
    if _collection is None:
        return []

    collection_count = await asyncio.to_thread(_collection.count)
    if collection_count == 0:
        return []

    where_conditions: list[dict[str, Any]] = [
        {"user_id": str(user_id)},
        {"session_id": str(session_id)},
    ]
    if topic_filter:
        where_conditions.append({"topic": str(topic_filter)})

    n_fetch = min(max(top_k * 3, 10) + len(exclude_message_ids or []), collection_count)

    try:
        results = await asyncio.to_thread(
            _collection.query,
            query_embeddings=[query_embedding],
            n_results=n_fetch,
            where={"$and": where_conditions},
        )
    except Exception as exc:
        logger.warning("ChromaDB session query failed: %s", exc)
        return []

    ids = results.get("ids", [[]])[0]
    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    excludes = set(exclude_message_ids or [])
    seen_parent_ids: set[str] = set()
    matches: list[dict[str, Any]] = []

    for doc_id, doc, meta, dist in zip(ids, docs, metas, distances):
        msg_id = str(meta.get("message_id", doc_id))
        parent_id = str(meta.get("parent_message_id", msg_id))
        user_msg_id = str(meta.get("user_message_id", ""))

        if (
            doc_id in excludes
            or msg_id in excludes
            or parent_id in excludes
            or (user_msg_id and user_msg_id in excludes)
        ):
            continue
        if parent_id in seen_parent_ids:
            continue

        similarity = 1.0 - float(dist)
        if similarity >= similarity_threshold:
            seen_parent_ids.add(parent_id)
            matches.append(
                {
                    "message_id": msg_id,
                    "role": meta.get("role", "user"),
                    "topic": meta.get("topic", "General > Discussion"),
                    "content": doc,
                    "similarity": round(similarity, 4),
                }
            )
        if len(matches) >= top_k:
            break

    return matches


async def query_cross_session_context(
    user_id: str,
    current_session_id: str,
    query_embedding: list[float],
    top_k: int = 2,
    similarity_threshold: float = 0.48,
) -> list[dict[str, Any]]:
    """Query ChromaDB across user's previous sessions for relevant long-term memory non-blockingly."""
    global _collection
    if _collection is None:
        return []

    collection_count = await asyncio.to_thread(_collection.count)
    if collection_count == 0:
        return []

    n_fetch = min(top_k * 3, collection_count)

    try:
        results = await asyncio.to_thread(
            _collection.query,
            query_embeddings=[query_embedding],
            n_results=n_fetch,
            where={
                "$and": [
                    {"user_id": str(user_id)},
                    {"session_id": {"$ne": str(current_session_id)}},
                ]
            },
        )
    except Exception as exc:
        logger.debug("Cross-session ChromaDB query skipped or failed: %s", exc)
        return []

    ids = results.get("ids", [[]])[0]
    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    seen_parent_ids: set[str] = set()
    matches: list[dict[str, Any]] = []

    for doc_id, doc, meta, dist in zip(ids, docs, metas, distances):
        parent_id = str(meta.get("parent_message_id", doc_id))
        if parent_id in seen_parent_ids:
            continue

        similarity = 1.0 - float(dist)
        if similarity >= similarity_threshold:
            seen_parent_ids.add(parent_id)
            matches.append(
                {
                    "message_id": str(meta.get("message_id", doc_id)),
                    "session_id": str(meta.get("session_id", "")),
                    "role": meta.get("role", "user"),
                    "topic": meta.get("topic", "General > Discussion"),
                    "content": doc,
                    "similarity": round(similarity, 4),
                }
            )
        if len(matches) >= top_k:
            break

    return matches
