from datetime import datetime

from pydantic import BaseModel, Field


class SessionOut(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime


class MessageOut(BaseModel):
    id: str
    session_id: str
    role: str
    content: str
    ts: datetime
    response_time_ms: int | None = None


class SendMessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=20000)


class SendMessageResponse(BaseModel):
    user_message: MessageOut
    assistant_message: MessageOut
    session: SessionOut
