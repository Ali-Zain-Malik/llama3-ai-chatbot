from pydantic import BaseModel, EmailStr, Field


class GoogleLoginRequest(BaseModel):
    credential: str = Field(description="Google ID token (JWT) from the GIS client")


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserPublic"


class UserPublic(BaseModel):
    id: str
    email: EmailStr
    name: str
    auth_provider: str
    profile_picture: str | None = None


TokenResponse.model_rebuild()
