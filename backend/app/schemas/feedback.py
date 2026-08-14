from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class Correctness(str, Enum):
    correct = "correct"
    partially = "partially"
    incorrect = "incorrect"


class LengthType(str, Enum):
    short = "short"
    to_the_point = "to_the_point"
    lengthy = "lengthy"


class FeedbackRequest(BaseModel):
    message_id: str
    rating: int = Field(ge=1, le=4)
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
