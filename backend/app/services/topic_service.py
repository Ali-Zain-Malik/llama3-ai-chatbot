"""Per-session topic resolution.

A topic belongs to exactly one session. For every turn the service decides which existing topic the
message continues (centroid similarity first, then a single LLM call when unsure) or names a new one.

`resolve_topic` never writes to MongoDB. The caller persists the result with `persist_topic_resolution`
once the assistant reply is saved, and undoes it with `rollback_topic_resolution` if the turn fails, so a
failed turn cannot leave behind an empty topic or a shifted centroid. Turn counts are not stored: they are
derived from messages by `get_topic_summaries`.
"""
from datetime import datetime, timezone
import json
import logging
import re
from typing import Any

from bson import ObjectId
import httpx
import numpy as np
from pymongo.errors import DuplicateKeyError

from app.config import settings
from app.models.chat import MESSAGES_COLLECTION, TOPICS_COLLECTION
from app.schemas.chat import TopicSummary

logger = logging.getLogger(__name__)

GENERIC_TOPIC = "General > Discussion"

# Greetings, acknowledgements and short follow-ups that inherit the ongoing topic
LOW_INFO_PATTERNS = [
    r"^(hi|hello|hey|greetings|good morning|good afternoon|good evening|howdy)(\s+there)?[\s!.]*$",
    r"^(ok|okay|k|cool|nice|great|awesome|got it|understood|sure|yep|yes|yeah|right)[\s!.]*$",
    r"^(thanks(\s+a\s+lot)?|thank\s+you(\s+so\s+much|\s+very\s+much)?|thx|cheers|ty)[\s!.]*$",
    r"^(tell me more|more|continue|go on|explain more|give an example|elaborate|next)[\s!.]*$",
    r"^(what else|what about that|why|how so)[\s?!.]*$",
]

_SMALL_WORDS = {"a", "an", "and", "as", "at", "but", "by", "for", "in", "of", "on", "or", "the", "to", "vs"}
_PREFIX_RE = re.compile(
    r"^\s*(?:the\s+)?(?:topic|category|label|answer|output|classification)(?:\s+name)?(?:\s+is)?\s*[:\-]\s*",
    re.IGNORECASE,
)
_PLACEHOLDER_RE = re.compile(r"category\s*>\s*subcategory\s*[:\-]?\s*", re.IGNORECASE)
_TIER_DISALLOWED = re.compile(r"[^\w\s#+&.'/\-]", re.UNICODE)


def normalize_name_key(name: str) -> str:
    """Normalize a topic name into a case/spacing-insensitive lookup key (Unicode aware)."""
    clean = re.sub(r"\s*>\s*", " > ", name.strip().lower())
    clean = re.sub(r"[^\w\s#+\-&>.]", "", clean, flags=re.UNICODE)
    return re.sub(r"\s+", " ", clean).strip()


def _smart_case(word: str, first: bool) -> str:
    """Capitalize all-lowercase words only; keep acronyms and camel case (NLP, JavaScript, II) intact."""
    if any(ch.isupper() for ch in word):
        return word
    if not first and word in _SMALL_WORDS:
        return word
    return word[:1].upper() + word[1:]


def _clean_tier(text: str, max_chars: int) -> str:
    text = _TIER_DISALLOWED.sub("", text)
    text = re.sub(r"\s+", " ", text).strip(" -./'")
    words = [_smart_case(w, i == 0) for i, w in enumerate(text.split(" ")) if w]
    out = ""
    for w in words:
        candidate = f"{out} {w}".strip()
        if len(candidate) > max_chars:
            break
        out = candidate
    if not out and words:
        out = words[0][:max_chars]
    return out.rstrip(" &")


def parse_topic_label(raw: str | None) -> str | None:
    """Turn model output into 'Category > Subcategory', or None when nothing usable is in it."""
    if not raw or not raw.strip():
        return None
    line = next((ln.strip() for ln in raw.splitlines() if ln.strip()), "")
    line = line.strip("`*\"'").rstrip(".")
    line = _PREFIX_RE.sub("", line)
    line = _PLACEHOLDER_RE.sub("", line).strip()
    if not line:
        return None
    line = re.sub(r"\s*(?:->|→|›|»|—|--)\s*", " > ", line)
    if ">" not in line:
        # "/" and ":" only separate tiers when no explicit ">" is present
        line = re.sub(r"\s*(?:/|:)\s*", " > ", line, count=1)
    parts = [p.strip() for p in line.split(">") if p.strip()]
    if not parts:
        return None
    if len(parts) >= 2:
        tier1, tier2 = _clean_tier(parts[0], 30), _clean_tier(parts[1], 40)
    else:
        tier1, tier2 = "General", _clean_tier(parts[0], 40)
    if not tier1 or not tier2:
        return None
    return f"{tier1} > {tier2}"


def normalize_topic_label(raw: str) -> str:
    """Like `parse_topic_label` but never returns None (unusable input becomes the generic topic)."""
    return parse_topic_label(raw) or GENERIC_TOPIC


def is_low_information_prompt(text: str) -> bool:
    """Check if the text is a brief greeting, acknowledgment, or short follow-up."""
    clean = text.strip().lower()
    if len(clean) == 0:
        return True
    for pat in LOW_INFO_PATTERNS:
        if re.match(pat, clean):
            return True
    return False


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Calculate the cosine similarity between two float vectors in [-1.0, 1.0]."""
    if not vec_a or not vec_b:
        return 0.0
    a = np.array(vec_a, dtype=np.float32)
    b = np.array(vec_b, dtype=np.float32)
    denom = np.linalg.norm(a) * np.linalg.norm(b)
    if denom == 0:
        return 0.0
    return float(np.dot(a, b) / denom)


def update_running_centroid(
    old_centroid: list[float] | None,
    embed_count: int,
    new_vector: list[float],
) -> tuple[list[float], int]:
    """Calculate running mean vector for a topic centroid and normalize it."""
    if not old_centroid or embed_count <= 0:
        norm_v = np.array(new_vector, dtype=np.float32)
        n = np.linalg.norm(norm_v)
        if n > 0:
            norm_v = norm_v / n
        return norm_v.tolist(), 1

    old_arr = np.array(old_centroid, dtype=np.float32)
    new_arr = np.array(new_vector, dtype=np.float32)
    updated = (old_arr * embed_count + new_arr) / (embed_count + 1)
    norm = np.linalg.norm(updated)
    if norm > 0:
        updated = updated / norm
    return updated.tolist(), embed_count + 1


async def llm_match_or_name_topic(
    prompt: str,
    assistant_reply: str = "",
    candidate_topics: list[str] | None = None,
) -> str | None:
    """Ask LLaMA 3 (JSON mode) to pick an existing topic or name a new one.

    Returns an existing candidate name, a new 'Category > Subcategory' label, or None when the model is
    unreachable or answers with nothing usable (the caller then falls back without inventing a name).
    """
    url = f"{settings.ollama_url.rstrip('/')}/api/chat"

    candidate_hint = ""
    if candidate_topics:
        cand_list = "\n".join(f"- {c}" for c in candidate_topics)
        candidate_hint = (
            f"Existing topics in this conversation:\n{cand_list}\n"
            'If the message belongs to or continues one of them, set "match" to that exact name. '
            'Otherwise set "match" to null.\n'
        )

    system_msg = (
        "You classify chat messages into topics. Respond with one JSON object and nothing else.\n"
        f"{candidate_hint}"
        'Schema: {"match": <existing topic name or null>, "category": <1-2 words>, "subcategory": <1-3 words>}\n'
        'When "match" is null, "category" and "subcategory" name the new topic, '
        'for example {"match": null, "category": "Programming", "subcategory": "Python"}.'
    )

    user_content = f"User message: {prompt[:350]}"
    if assistant_reply:
        user_content += f"\nAssistant response summary: {assistant_reply[:180]}"

    payload = {
        "model": settings.ollama_model,
        "messages": [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_content},
        ],
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.0, "num_predict": 64},
    }

    timeout = httpx.Timeout(connect=3.0, read=15.0, write=5.0, pool=3.0)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(url, json=payload)
        if resp.status_code != 200:
            logger.warning("Topic LLM returned HTTP %s", resp.status_code)
            return None
        raw = (resp.json().get("message") or {}).get("content", "").strip()
    except Exception as exc:
        logger.warning("LLM topic matching/naming failed (%s: %s)", type(exc).__name__, exc)
        return None

    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return parse_topic_label(raw)
    if not isinstance(data, dict):
        return None

    match = data.get("match")
    if isinstance(match, str) and match.strip() and candidate_topics:
        key = normalize_name_key(match)
        for cand in candidate_topics:
            if normalize_name_key(cand) == key:
                return cand

    category, subcategory = data.get("category"), data.get("subcategory")
    if isinstance(category, str) and isinstance(subcategory, str):
        return parse_topic_label(f"{category} > {subcategory}")
    return None


def _reuse(existing: dict, user_embedding: list[float] | None) -> dict[str, Any]:
    """Resolution that assigns the turn to an existing topic (centroid updated in memory only)."""
    topic = dict(existing)
    resolution = {
        "topic": topic,
        "is_new": False,
        "persisted": False,
        "prev_centroid": list(existing.get("centroid") or []),
        "prev_embed_count": existing.get("embed_count", 0),
    }
    if user_embedding is not None:
        topic["centroid"], topic["embed_count"] = update_running_centroid(
            existing.get("centroid"), existing.get("embed_count", 0), user_embedding
        )
    return resolution


def _new(
    user_id: ObjectId,
    session_id: ObjectId,
    name: str,
    user_embedding: list[float] | None,
) -> dict[str, Any]:
    """Resolution that creates a brand-new topic (not inserted until `persist_topic_resolution`)."""
    centroid, count = (
        update_running_centroid(None, 0, user_embedding) if user_embedding is not None else ([], 0)
    )
    topic = {
        "_id": ObjectId(),
        "session_id": session_id,
        "user_id": user_id,
        "name": name,
        "name_key": normalize_name_key(name),
        "centroid": centroid,
        "embed_count": count,
        "created_at": datetime.now(timezone.utc),
    }
    return {
        "topic": topic,
        "is_new": True,
        "persisted": False,
        "prev_centroid": [],
        "prev_embed_count": 0,
    }


def _find_by_key(topics: list[dict], name: str) -> dict | None:
    key = normalize_name_key(name)
    for t in topics:
        if t.get("name_key") == key or normalize_name_key(t.get("name", "")) == key:
            return t
    return None


async def resolve_topic(
    db: Any,
    user_id: ObjectId,
    session_id: ObjectId,
    user_text: str,
    user_embedding: list[float] | None,
    last_topic_doc: dict | None = None,
    assistant_reply: str = "",
) -> dict[str, Any]:
    """Decide which topic this turn belongs to. Reads MongoDB, writes nothing.

    Order: first turn -> name it; centroid similarity >= threshold -> reuse; greeting/short follow-up ->
    previous topic; otherwise one LLM call that picks a candidate or names a new topic. If the LLM is
    unavailable, fall back to the nearest topic, then the previous topic, then the generic topic.
    """
    cursor = db[TOPICS_COLLECTION].find({"session_id": session_id, "user_id": user_id})
    existing = [doc async for doc in cursor]
    low_info = is_low_information_prompt(user_text)

    if not existing:
        name = GENERIC_TOPIC if low_info else (
            await llm_match_or_name_topic(user_text, assistant_reply) or GENERIC_TOPIC
        )
        return _new(user_id, session_id, name, user_embedding)

    scored: list[tuple[float, dict]] = []
    if user_embedding is not None:
        for t in existing:
            c = t.get("centroid")
            if c and len(c) == len(user_embedding):
                scored.append((cosine_similarity(user_embedding, c), t))
    scored.sort(key=lambda x: x[0], reverse=True)
    best_sim, best_topic = scored[0] if scored else (-1.0, None)

    if best_topic is not None and best_sim >= settings.topic_reuse_threshold:
        logger.info(
            "Topic centroid match (sim=%.3f >= %.2f): reusing '%s' with 0 LLM calls",
            best_sim, settings.topic_reuse_threshold, best_topic["name"],
        )
        return _reuse(best_topic, user_embedding)

    last_topic = None
    if last_topic_doc is not None:
        last_topic = next((t for t in existing if t["_id"] == last_topic_doc.get("_id")), None)

    if low_info and last_topic is not None:
        logger.info("Low-information prompt: inheriting last topic '%s'", last_topic.get("name"))
        return _reuse(last_topic, user_embedding)

    candidates = [t["name"] for _, t in scored[: settings.topic_candidate_count]]
    if not candidates:
        candidates = [t["name"] for t in existing[: settings.topic_candidate_count]]

    name = await llm_match_or_name_topic(user_text, assistant_reply, candidate_topics=candidates)

    if name is None:
        if best_topic is not None and best_sim >= settings.topic_fallback_threshold:
            return _reuse(best_topic, user_embedding)
        if last_topic is not None:
            return _reuse(last_topic, user_embedding)
        name = GENERIC_TOPIC

    match = _find_by_key(existing, name)
    if match is not None:
        return _reuse(match, user_embedding)
    return _new(user_id, session_id, name, user_embedding)


async def persist_topic_resolution(db: Any, resolution: dict[str, Any]) -> None:
    """Write the outcome of `resolve_topic`: insert a new topic or store the updated centroid."""
    topic = resolution["topic"]
    if resolution["is_new"]:
        try:
            await db[TOPICS_COLLECTION].insert_one(topic)
        except DuplicateKeyError:
            # Same (session_id, name_key) already stored: use that topic instead.
            existing = await db[TOPICS_COLLECTION].find_one(
                {"session_id": topic["session_id"], "name_key": topic["name_key"]}
            )
            if existing is None:
                raise
            resolution.update(_reuse(existing, None))
            resolution["persisted"] = True
            return
    elif topic.get("centroid"):
        await db[TOPICS_COLLECTION].update_one(
            {"_id": topic["_id"]},
            {"$set": {"centroid": topic["centroid"], "embed_count": topic.get("embed_count", 0)}},
        )
    resolution["persisted"] = True


async def rollback_topic_resolution(db: Any, resolution: dict[str, Any] | None) -> None:
    """Undo `persist_topic_resolution` for a turn that did not complete."""
    if not resolution or not resolution.get("persisted"):
        return
    topic = resolution["topic"]
    if resolution["is_new"]:
        await db[TOPICS_COLLECTION].delete_one({"_id": topic["_id"]})
    else:
        await db[TOPICS_COLLECTION].update_one(
            {"_id": topic["_id"]},
            {"$set": {
                "centroid": resolution["prev_centroid"],
                "embed_count": resolution["prev_embed_count"],
            }},
        )
    resolution["persisted"] = False


async def get_topic_summaries(
    db: Any,
    user_id: ObjectId,
    session_ids: list[ObjectId],
) -> dict[str, list[TopicSummary]]:
    """Topics per session with turn counts and last activity derived from messages (single source of truth).

    A turn counts once its assistant reply exists. Topics with no completed turn are omitted.
    """
    if not session_ids:
        return {}

    stats: dict[ObjectId, dict] = {}
    pipeline = [
        {"$match": {
            "user_id": user_id,
            "session_id": {"$in": session_ids},
            "role": "assistant",
            "topic_id": {"$ne": None},
        }},
        {"$group": {"_id": "$topic_id", "turn_count": {"$sum": 1}, "last_active_at": {"$max": "$ts"}}},
    ]
    async for row in db[MESSAGES_COLLECTION].aggregate(pipeline):
        stats[row["_id"]] = row

    out: dict[str, list[TopicSummary]] = {}
    cursor = db[TOPICS_COLLECTION].find(
        {"session_id": {"$in": session_ids}, "user_id": user_id}, {"centroid": 0}
    )
    async for t in cursor:
        row = stats.get(t["_id"])
        if not row:
            continue
        out.setdefault(str(t["session_id"]), []).append(
            TopicSummary(
                id=str(t["_id"]),
                name=t["name"],
                turn_count=row["turn_count"],
                last_active_at=row["last_active_at"],
            )
        )
    for summaries in out.values():
        summaries.sort(key=lambda s: s.last_active_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    return out
