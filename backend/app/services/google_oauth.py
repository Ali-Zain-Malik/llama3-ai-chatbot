from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from app.config import settings


class GoogleAuthError(Exception):
    pass


_request = google_requests.Request()


def verify_google_id_token(credential: str) -> dict:
    """Verify a Google ID token (JWT) and return the claims.

    Validates signature, expiration, and audience against the configured
    GOOGLE_CLIENT_ID. Returns the decoded claims dict on success.
    """
    if not settings.google_client_id:
        raise GoogleAuthError("Google OAuth is not configured on the server")
    try:
        claims = id_token.verify_oauth2_token(credential, _request, settings.google_client_id)
    except ValueError as exc:
        raise GoogleAuthError(f"invalid Google ID token: {exc}") from exc

    if claims.get("iss") not in ("accounts.google.com", "https://accounts.google.com"):
        raise GoogleAuthError("issuer is not Google")
    return claims
