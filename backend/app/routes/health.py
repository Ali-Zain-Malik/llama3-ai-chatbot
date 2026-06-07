from fastapi import APIRouter

from app.database import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict:
    db = get_db()
    await db.command("ping")
    return {"status": "ok", "db": db.name}
