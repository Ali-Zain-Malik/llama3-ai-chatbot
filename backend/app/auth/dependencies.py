from bson import ObjectId
from bson.errors import InvalidId
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.database import get_db
from app.models.user import USERS_COLLECTION
from app.schemas.auth import UserPublic
from app.utils.security import decode_access_token

bearer_scheme = HTTPBearer(auto_error=True)


def user_doc_to_public(doc: dict) -> UserPublic:
    return UserPublic(
        id=str(doc["_id"]),
        email=doc["email"],
        name=doc["name"],
        auth_provider=doc.get("auth_provider", "google"),
        profile_picture=doc.get("profile_picture"),
    )


async def get_current_user(
    creds: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> UserPublic:
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_access_token(creds.credentials)
    except ValueError as exc:
        raise credentials_exc from exc

    user_id = payload.get("sub")
    if not user_id:
        raise credentials_exc

    try:
        oid = ObjectId(user_id)
    except InvalidId as exc:
        raise credentials_exc from exc

    db = get_db()
    doc = await db[USERS_COLLECTION].find_one({"_id": oid})
    if doc is None:
        raise credentials_exc
    return user_doc_to_public(doc)
