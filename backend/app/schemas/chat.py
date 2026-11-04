from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class TopicSummary(BaseModel):
    id: str
    name: str
    turn_count: int = 0
    last_active_at: datetime | None = None


class MessageOut(BaseModel):
    id: str
    session_id: str
    role: str
    content: str
    topic: str | None = None
    topic_id: str | None = None
    turn_id: str | None = None
    ts: datetime
    response_time_ms: int | None = None


class TurnOut(BaseModel):
    turn_id: str
    user_message: MessageOut
    assistant_message: MessageOut
    ts: datetime


class TopicTurnsPage(BaseModel):
    topic: TopicSummary
    page: int
    page_size: int
    total_turns: int
    total_pages: int
    turns: list[TurnOut]


class SessionOut(BaseModel):
    id: str
    title: str
    status: str = "active"
    topic_label: str | None = None
    topics: list[TopicSummary] = []
    analytics_summary: dict | None = None
    created_at: datetime
    updated_at: datetime


class SendMessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=20000)


class SendMessageResponse(BaseModel):
    user_message: MessageOut
    assistant_message: MessageOut
    session: SessionOut
