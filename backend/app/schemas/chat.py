from datetime import datetime

from pydantic import BaseModel, Field


class SessionOut(BaseModel):
    id: str
    title: str
    status: str = "active"
    topic_label: str | None = None
    topics: list[str] = []
    topic_groups: list[dict] = []
    analytics_summary: dict | None = None
    created_at: datetime
    updated_at: datetime


class MessageOut(BaseModel):
    id: str
    session_id: str
    role: str
    content: str
    topic: str | None = None
    ts: datetime
    response_time_ms: int | None = None


class SendMessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=20000)
    active_topic: str | None = Field(default=None, max_length=120)


class SendMessageResponse(BaseModel):
    user_message: MessageOut
    assistant_message: MessageOut
    session: SessionOut

