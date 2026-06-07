from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class Correctness(str, Enum):
    correct = "correct"
    partially = "partially"
    incorrect = "incorrect"


class LengthType(str, Enum):
    too_short = "too_short"
    just_right = "just_right"
    too_long = "too_long"


class FeedbackRequest(BaseModel):
    message_id: str
    rating: int = Field(ge=1, le=5)
    correctness: Correctness
    length_type: LengthType


class FeedbackOut(BaseModel):
    id: str
    message_id: str
    session_id: str
    rating: int
    correctness: Correctness
    length_type: LengthType
    created_at: datetime
    updated_at: datetime
