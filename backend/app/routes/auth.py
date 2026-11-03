import asyncio
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.dependencies import get_current_user, user_doc_to_public
from app.database import get_db
from app.models.user import USERS_COLLECTION
from app.schemas.auth import GoogleLoginRequest, TokenResponse, UserPublic
from app.services.google_oauth import GoogleAuthError, verify_google_id_token
from app.utils.security import create_access_token

router = APIRouter(prefix="/auth", tags=["auth"])


def _issue_token_for(doc: dict) -> TokenResponse:
    user = user_doc_to_public(doc)
    token = create_access_token(subject=user.id)
    return TokenResponse(access_token=token, user=user)


@router.post("/google", response_model=TokenResponse)
async def google_login(payload: GoogleLoginRequest) -> TokenResponse:
    try:
        claims = await asyncio.to_thread(verify_google_id_token, payload.credential)
    except GoogleAuthError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from exc

    # Enforce verified email from Google (Item 10)
    if not claims.get("email_verified", False):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Google email is not verified")

    google_id = claims["sub"]
    email = claims.get("email", "").lower()
    if not email:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Google account has no email")

    db = get_db()
    now = datetime.now(timezone.utc)
    picture = claims.get("picture") or None

    # First lookup by google_id; if not found, lookup by verified email to link account (Item 10)
    doc = await db[USERS_COLLECTION].find_one({"google_id": google_id})
    if doc is None:
        doc = await db[USERS_COLLECTION].find_one({"email": email})
        if doc is not None:
            # Link Google credentials to existing email account
            updates: dict = {
                "google_id": google_id,
                "auth_provider": "google",
                "updated_at": now,
            }
            if picture and not doc.get("profile_picture"):
                updates["profile_picture"] = picture
            await db[USERS_COLLECTION].update_one({"_id": doc["_id"]}, {"$set": updates})
            doc.update(updates)
        else:
            # Create new user record
            doc = {
                "email": email,
                "name": claims.get("name") or email.split("@")[0],
                "google_id": google_id,
                "auth_provider": "google",
                "profile_picture": picture,
                "created_at": now,
                "updated_at": now,
            }
            result = await db[USERS_COLLECTION].insert_one(doc)
            doc["_id"] = result.inserted_id
    else:
        updates = {"updated_at": now}
        if picture and doc.get("profile_picture") != picture:
            updates["profile_picture"] = picture
        await db[USERS_COLLECTION].update_one({"_id": doc["_id"]}, {"$set": updates})
        doc.update(updates)

    return _issue_token_for(doc)


@router.get("/me", response_model=UserPublic)
async def me(current_user: UserPublic = Depends(get_current_user)) -> UserPublic:
    return current_user
