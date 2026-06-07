"""Topic classification over chat sessions using TF-IDF + KMeans.

Treats each session as one document (concatenated user messages), clusters
those documents, and labels each cluster by its top centroid terms.
"""
import logging
from typing import Any

from bson import ObjectId

from app.models.chat import MESSAGES_COLLECTION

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
    """Cluster sessions by user-message content.

    Args:
        db: Motor database handle.
        user_id: If provided, restrict to this user's sessions.
        n_clusters: Desired number of clusters; capped at the number of
            sessions actually available.
        top_terms: Number of centroid terms to use as the cluster label.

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
        {"$group": {"_id": "$session_id", "text": {"$push": "$content"}}},
    ]

    sessions: list[dict[str, str]] = []
    async for row in db[MESSAGES_COLLECTION].aggregate(pipeline):
        joined = " ".join(row["text"]).strip()
        if len(joined) < MIN_TEXT_LEN:
            continue
        sessions.append({"session_id": str(row["_id"]), "text": joined})

    if not sessions:
        return _empty_result()

    actual_k = max(1, min(n_clusters, len(sessions)))

    # Imported lazily so a missing analytics dep doesn't break unrelated routes.
    from sklearn.cluster import KMeans
    from sklearn.feature_extraction.text import TfidfVectorizer

    corpus = [s["text"] for s in sessions]
    try:
        vectorizer = TfidfVectorizer(
            max_features=200,
            stop_words="english",
            min_df=1,
            ngram_range=(1, 2),
        )
        matrix = vectorizer.fit_transform(corpus)
    except ValueError as exc:
        logger.warning("TF-IDF vocabulary empty: %s", exc)
        return _empty_result(len(sessions))

    km = KMeans(n_clusters=actual_k, random_state=42, n_init=10)
    labels = km.fit_predict(matrix).tolist()
    centers = km.cluster_centers_
    feature_names = vectorizer.get_feature_names_out()

    clusters: list[dict[str, Any]] = []
    for cid in range(actual_k):
        center = centers[cid]
        top_idx = center.argsort()[::-1][:top_terms]
        top_words = [feature_names[i] for i in top_idx if center[i] > 0]
        label = " · ".join(top_words) if top_words else f"Topic {cid + 1}"
        member_sids = [s["session_id"] for s, l in zip(sessions, labels) if l == cid]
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
