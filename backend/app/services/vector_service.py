import asyncio
import logging
from pathlib import Path
from typing import Any

from app.config import settings
from app.services.embedding_service import chunk_text, get_embedding

logger = logging.getLogger(__name__)

_client: Any = None
_collection: Any = None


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
