"""Topic classification over chat sessions using dense vector embeddings + KMeans.

Treats each session as one document (concatenated user messages), embeds
those documents with Ollama nomic-embed-text, clusters those vectors,
and labels each cluster by voting from member sessions' actual topics.
"""
from collections import Counter
import logging
from typing import Any

import numpy as np
from bson import ObjectId

from app.models.chat import MESSAGES_COLLECTION
from app.services.embedding_service import get_embedding

logger = logging.getLogger(__name__)

MIN_TEXT_LEN = 5


def _empty_result(n_sessions: int = 0) -> dict[str, Any]:
    return {
        "n_sessions": n_sessions,
        "n_clusters": 0,
        "clusters": [],
        "session_topic": {},
    }


async def classify_topics(
    db,
    user_id: str | None = None,
    *,
    n_clusters: int = 5,
    top_terms: int = 3,
) -> dict[str, Any]:
    """Cluster sessions by user-message content using dense vector embeddings or TF-IDF.

    Args:
        db: Motor database handle.
        user_id: If provided, restrict to this user's sessions.
        n_clusters: Desired number of clusters; capped at the number of
            sessions actually available.
        top_terms: Number of centroid terms to use as the cluster label in TF-IDF.

    Returns a dict with shape:
        {
          "n_sessions": int,
          "n_clusters": int,
          "clusters": [{"id", "label", "size", "session_ids"}, ...],
          "session_topic": {session_id_str: cluster_id, ...},
        }
    """
    match: dict[str, Any] = {"role": "user"}
    if user_id is not None:
        match["user_id"] = ObjectId(user_id)

    pipeline = [
        {"$match": match},
        {"$sort": {"ts": 1}},
        {
            "$group": {
                "_id": "$session_id",
                "text": {"$push": "$content"},
                "topics": {"$push": "$topic"},
            }
        },
    ]

    sessions: list[dict[str, str]] = []
    session_topics: dict[str, list[str]] = {}
    async for row in db[MESSAGES_COLLECTION].aggregate(pipeline):
        joined = " ".join(row.get("text", [])).strip()
        if len(joined) < MIN_TEXT_LEN:
            continue
        sid = str(row["_id"])
        sessions.append({"session_id": sid, "text": joined})
        session_topics[sid] = [t for t in row.get("topics", []) if t]

    if not sessions:
        return _empty_result()

    actual_k = max(1, min(n_clusters, len(sessions)))

    from sklearn.cluster import KMeans

    # Attempt clustering using dense nomic-embed-text vectors
    dense_embeddings: list[list[float]] = []
    try:
        for s in sessions:
            emb = await get_embedding(s["text"][:2000])
            dense_embeddings.append(emb)
        matrix = np.array(dense_embeddings, dtype=np.float32)
    except Exception as exc:
        logger.warning("Dense embedding failed in analytics (%s), falling back to TF-IDF", exc)
        matrix = None

    if matrix is not None:
        km = KMeans(n_clusters=actual_k, random_state=42, n_init=10)
        labels = km.fit_predict(matrix).tolist()

        clusters: list[dict[str, Any]] = []
        for cid in range(actual_k):
            member_sids = [s["session_id"] for s, l in zip(sessions, labels) if l == cid]

            # Label cluster by voting most frequent topic from member sessions (Item 2 fix)
            topic_counts = Counter(
                t for sid in member_sids for t in session_topics.get(sid, [])
                if t and t not in ("General", "General > Discussion")
            )
            if not topic_counts:
                topic_counts = Counter(
                    t for sid in member_sids for t in session_topics.get(sid, []) if t
                )

            most_common = topic_counts.most_common(1)
            label = most_common[0][0] if most_common else f"Topic Cluster {cid + 1}"

            clusters.append(
                {
                    "id": cid,
                    "label": f"{label} (Group {cid + 1})" if actual_k > 1 else label,
                    "size": len(member_sids),
                    "session_ids": member_sids,
                }
            )

        session_topic = {s["session_id"]: labels[i] for i, s in enumerate(sessions)}
        return {
            "n_sessions": len(sessions),
            "n_clusters": actual_k,
            "clusters": clusters,
            "session_topic": session_topic,
        }

    # Fallback to TF-IDF if Ollama embeddings are unavailable
    from sklearn.feature_extraction.text import TfidfVectorizer

    corpus = [s["text"] for s in sessions]
    try:
        vectorizer = TfidfVectorizer(
            max_features=200,
            stop_words="english",
            min_df=1,
            ngram_range=(1, 2),
        )
        tfidf_matrix = vectorizer.fit_transform(corpus)
    except ValueError as exc:
        logger.warning("TF-IDF vocabulary empty: %s", exc)
        return _empty_result(len(sessions))

    km = KMeans(n_clusters=actual_k, random_state=42, n_init=10)
    labels = km.fit_predict(tfidf_matrix).tolist()
    centers = km.cluster_centers_
    feature_names = vectorizer.get_feature_names_out()

    clusters = []
    for cid in range(actual_k):
        center = centers[cid]
        top_idx = center.argsort()[::-1][:top_terms]
        top_words = [feature_names[i] for i in top_idx if center[i] > 0]
        member_sids = [s["session_id"] for s, l in zip(sessions, labels) if l == cid]

        # Prioritize member topics if available, else TF-IDF top terms
        topic_counts = Counter(
            t for sid in member_sids for t in session_topics.get(sid, [])
            if t and t not in ("General", "General > Discussion")
        )
        if topic_counts:
            label = topic_counts.most_common(1)[0][0]
        elif top_words:
            label = " · ".join(top_words)
        else:
            label = f"Topic {cid + 1}"

        clusters.append(
            {
                "id": cid,
                "label": label,
                "size": len(member_sids),
                "session_ids": member_sids,
            }
        )

    session_topic = {s["session_id"]: labels[i] for i, s in enumerate(sessions)}
    return {
        "n_sessions": len(sessions),
        "n_clusters": actual_k,
        "clusters": clusters,
        "session_topic": session_topic,
    }
