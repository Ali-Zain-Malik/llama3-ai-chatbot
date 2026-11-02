"""Analytics endpoints — return Plotly figure JSON ready to render."""
import json
import logging

import pandas as pd
import plotly.graph_objects as go
from bson import ObjectId
from fastapi import APIRouter, Depends
from plotly.subplots import make_subplots

from app.analytics.engine import (
    compute_metrics_from_db,
    generate_analytical_tables,
    generate_plotly_graphs,
    get_baseline_benchmark_data,
)
from app.analytics.topics import classify_topics
from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models.chat import MESSAGES_COLLECTION
from app.models.chat import MESSAGES_COLLECTION, SESSIONS_COLLECTION
from app.models.feedback import FEEDBACK_COLLECTION
from app.schemas.auth import UserPublic

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/analytics", tags=["analytics"])

BRAND_PRIMARY = "#7c3aed"
BRAND_SECONDARY = "#a78bfa"
BRAND_TERTIARY = "#c4b5fd"
TEXT_COLOR = "#e4e4e7"


def _fig_to_dict(fig: go.Figure) -> dict:
    return json.loads(fig.to_json())


def _apply_theme(fig: go.Figure, title: str) -> None:
    fig.update_layout(
        title=title,
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font={"color": TEXT_COLOR},
        margin={"l": 50, "r": 30, "t": 60, "b": 60},
    )
    fig.update_xaxes(gridcolor="rgba(255,255,255,0.05)", zeroline=False)
    fig.update_yaxes(gridcolor="rgba(255,255,255,0.05)", zeroline=False)


def _empty_fig(title: str) -> dict:
    fig = go.Figure()
    _apply_theme(fig, title)
    fig.add_annotation(
        text="No data yet",
        showarrow=False,
        x=0.5,
        y=0.5,
        xref="paper",
        yref="paper",
        font={"color": "#71717a", "size": 14},
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _fig_to_dict(fig)


@router.get("/dashboard-summary")
async def dashboard_summary(
    session_id: str | None = None,
    user: UserPublic = Depends(get_current_user),
) -> dict:
    """Retrieve high-level KPIs, 4 analytical tables, and session metadata (FR14, FR17, FR18, FR19)."""
    db = get_db()
    u_oid = ObjectId(user.id)

    # Fetch all user sessions for the filter dropdown
    sessions_cursor = db[SESSIONS_COLLECTION].find({"user_id": u_oid}).sort("updated_at", -1)
    all_sessions = [
        {
            "id": str(s["_id"]),
            "title": s.get("title", "New chat"),
            "status": s.get("status", "active"),
            "topic_label": s.get("topic_label"),
            "created_at": s.get("created_at"),
        }
        async for s in sessions_cursor
    ]

    msg_query: dict = {"user_id": u_oid}
    fb_query: dict = {"user_id": u_oid}
    if session_id:
        s_oid = ObjectId(session_id)
        msg_query["session_id"] = s_oid
        fb_query["session_id"] = s_oid

    messages = [doc async for doc in db[MESSAGES_COLLECTION].find(msg_query)]
    feedbacks = [doc async for doc in db[FEEDBACK_COLLECTION].find(fb_query)]

    # Compute comprehensive metrics
    target_sessions = [s for s in all_sessions if s["id"] == session_id] if session_id else all_sessions
    metrics = compute_metrics_from_db(target_sessions, messages, feedbacks)
    tables = generate_analytical_tables(metrics)

    return {
        "kpis": metrics["kpis"],
        "tables": tables,
        "is_baseline": metrics["is_baseline"],
        "available_sessions": all_sessions,
        "selected_session_id": session_id,
    }


@router.get("/graphs")
async def get_analytics_graphs(
    session_id: str | None = None,
    user: UserPublic = Depends(get_current_user),
) -> dict:
    """Retrieve all 7 visual Plotly figures prescribed in FR20."""
    db = get_db()
    u_oid = ObjectId(user.id)

    msg_query: dict = {"user_id": u_oid}
    fb_query: dict = {"user_id": u_oid}
    if session_id:
        s_oid = ObjectId(session_id)
        msg_query["session_id"] = s_oid
        fb_query["session_id"] = s_oid

    sessions = [doc async for doc in db[SESSIONS_COLLECTION].find({"user_id": u_oid})]
    messages = [doc async for doc in db[MESSAGES_COLLECTION].find(msg_query)]
    feedbacks = [doc async for doc in db[FEEDBACK_COLLECTION].find(fb_query)]

    target_sessions = [s for s in sessions if str(s["_id"]) == session_id] if session_id else sessions
    metrics = compute_metrics_from_db(target_sessions, messages, feedbacks)
    graphs = generate_plotly_graphs(metrics)

    return {
        "graphs": graphs,
        "is_baseline": metrics["is_baseline"],
        "selected_session_id": session_id,
    }


@router.get("/feedback-distribution")
async def feedback_distribution(user: UserPublic = Depends(get_current_user)) -> dict:
    db = get_db()
    rows: list[dict] = []
    async for doc in db[FEEDBACK_COLLECTION].find({"user_id": ObjectId(user.id)}):
        rows.append(
            {
                "rating": doc["rating"],
                "correctness": doc["correctness"],
                "length_type": doc["length_type"],
            }
        )

    if not rows:
        return _empty_fig("Feedback distribution")

    df = pd.DataFrame(rows)

    rating_counts = df["rating"].value_counts().reindex([1, 2, 3, 4, 5], fill_value=0)
    corr_order = ["correct", "partially", "incorrect"]
    corr_counts = df["correctness"].value_counts().reindex(corr_order, fill_value=0)
    len_order = ["short", "to_the_point", "lengthy"]
    len_counts = df["length_type"].value_counts().reindex(len_order, fill_value=0)

    fig = make_subplots(
        rows=1,
        cols=3,
        subplot_titles=("Rating", "Correctness", "Length"),
        horizontal_spacing=0.12,
    )
    fig.add_trace(
        go.Bar(
            x=[str(i) for i in rating_counts.index],
            y=rating_counts.values.tolist(),
            marker_color=BRAND_PRIMARY,
            showlegend=False,
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Bar(
            x=corr_counts.index.tolist(),
            y=corr_counts.values.tolist(),
            marker_color=BRAND_SECONDARY,
            showlegend=False,
        ),
        row=1,
        col=2,
    )
    fig.add_trace(
        go.Bar(
            x=[{"short": "Short", "to_the_point": "To the Point", "lengthy": "Lengthy"}.get(label, label) for label in len_counts.index],
            y=len_counts.values.tolist(),
            marker_color=BRAND_TERTIARY,
            showlegend=False,
        ),
        row=1,
        col=3,
    )
    _apply_theme(fig, f"Feedback distribution ({len(df)} ratings)")
    return _fig_to_dict(fig)


@router.get("/topic-breakdown")
async def topic_breakdown(user: UserPublic = Depends(get_current_user)) -> dict:
    db = get_db()
    result = await classify_topics(db, user_id=user.id, n_clusters=5)

    if not result["clusters"]:
        return _empty_fig("Topic breakdown")

    clusters = sorted(result["clusters"], key=lambda c: -c["size"])
    labels = [c["label"] for c in clusters]
    sizes = [c["size"] for c in clusters]

    fig = go.Figure(
        go.Bar(
            x=labels,
            y=sizes,
            marker_color=BRAND_PRIMARY,
            hovertemplate="<b>%{x}</b><br>%{y} sessions<extra></extra>",
        )
    )
    _apply_theme(
        fig,
        f"Topic breakdown — {result['n_sessions']} sessions, {result['n_clusters']} clusters",
    )
    fig.update_layout(xaxis_title="Topic", yaxis_title="Sessions")
    return _fig_to_dict(fig)


@router.get("/message-volume")
async def message_volume(user: UserPublic = Depends(get_current_user)) -> dict:
    db = get_db()
    rows: list[dict] = []
    async for doc in db[MESSAGES_COLLECTION].find(
        {"user_id": ObjectId(user.id)}, {"ts": 1, "role": 1}
    ):
        rows.append({"ts": doc["ts"], "role": doc["role"]})

    if not rows:
        return _empty_fig("Message volume over time")

    df = pd.DataFrame(rows)
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    df["day"] = df["ts"].dt.floor("D")

    pivot = df.groupby(["day", "role"]).size().unstack(fill_value=0)
    if pivot.empty:
        return _empty_fig("Message volume over time")

    full_index = pd.date_range(pivot.index.min(), pivot.index.max(), freq="D", tz="UTC")
    pivot = pivot.reindex(full_index, fill_value=0)

    fig = go.Figure()
    if "user" in pivot.columns:
        fig.add_trace(
            go.Scatter(
                x=pivot.index,
                y=pivot["user"],
                mode="lines+markers",
                name="User",
                line={"color": BRAND_SECONDARY, "width": 2},
            )
        )
    if "assistant" in pivot.columns:
        fig.add_trace(
            go.Scatter(
                x=pivot.index,
                y=pivot["assistant"],
                mode="lines+markers",
                name="Assistant",
                line={"color": BRAND_PRIMARY, "width": 2},
            )
        )
    _apply_theme(fig, "Message volume over time")
    fig.update_layout(xaxis_title="Date (UTC)", yaxis_title="Messages")
    return _fig_to_dict(fig)
