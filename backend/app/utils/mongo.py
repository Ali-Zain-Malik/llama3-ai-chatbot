from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException, status


def to_object_id(value: str | ObjectId | None, field_name: str = "id") -> ObjectId:
    """Safely convert a string or existing ObjectId into an ObjectId, raising HTTP 400 on error."""
    if value is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Missing required parameter '{field_name}'",
        )
    if isinstance(value, ObjectId):
        return value
    try:
        return ObjectId(value)
    except (InvalidId, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid ObjectId format for '{field_name}': '{value}'",
        ) from exc


_oid = to_object_id

