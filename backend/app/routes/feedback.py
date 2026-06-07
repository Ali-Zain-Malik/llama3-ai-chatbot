from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models.chat import MESSAGES_COLLECTION
from app.models.feedback import FEEDBACK_COLLECTION
from app.schemas.auth import UserPublic
from app.schemas.feedback import FeedbackOut, FeedbackRequest

router = APIRouter(prefix="/feedback", tags=["feedback"])


def _oid(value: str) -> ObjectId:
    try:
        return ObjectId(value)
    except InvalidId as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid id") from exc


def _feedback_out(doc: dict) -> FeedbackOut:
    return FeedbackOut(
        id=str(doc["_id"]),
        message_id=str(doc["message_id"]),
        session_id=str(doc["session_id"]),
        rating=doc["rating"],
        correctness=doc["correctness"],
        length_type=doc["length_type"],
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )


@router.post("", response_model=FeedbackOut)
async def submit_feedback(
    payload: FeedbackRequest,
    user: UserPublic = Depends(get_current_user),
) -> FeedbackOut:
    db = get_db()
    msg_oid = _oid(payload.message_id)

    msg = await db[MESSAGES_COLLECTION].find_one(
        {"_id": msg_oid, "user_id": _oid(user.id), "role": "assistant"}
    )
    if msg is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "message not found or not eligible for feedback"
        )

    now = datetime.now(timezone.utc)
    await db[FEEDBACK_COLLECTION].update_one(
        {"message_id": msg_oid},
        {
            "$set": {
                "rating": payload.rating,
                "correctness": payload.correctness.value,
                "length_type": payload.length_type.value,
                "updated_at": now,
            },
            "$setOnInsert": {
                "message_id": msg_oid,
                "session_id": msg["session_id"],
                "user_id": _oid(user.id),
                "created_at": now,
            },
        },
        upsert=True,
    )
    doc = await db[FEEDBACK_COLLECTION].find_one({"message_id": msg_oid})
    return _feedback_out(doc)


@router.get("", response_model=list[FeedbackOut])
async def list_feedback(
    session_id: str = Query(...),
    user: UserPublic = Depends(get_current_user),
) -> list[FeedbackOut]:
    db = get_db()
    cursor = db[FEEDBACK_COLLECTION].find(
        {"session_id": _oid(session_id), "user_id": _oid(user.id)}
    )
    return [_feedback_out(doc) async for doc in cursor]
