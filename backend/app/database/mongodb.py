import logging

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.config import settings

logger = logging.getLogger(__name__)


class _MongoState:
    client: AsyncIOMotorClient | None = None
    db: AsyncIOMotorDatabase | None = None


_state = _MongoState()


async def connect_to_mongo() -> None:
    _state.client = AsyncIOMotorClient(
        settings.mongodb_url,
        uuidRepresentation="standard",
        serverSelectionTimeoutMS=5000,
    )
    await _state.client.admin.command("ping")
    _state.db = _state.client[settings.mongodb_db_name]
    logger.info("Connected to MongoDB at %s (db=%s)", settings.mongodb_url, settings.mongodb_db_name)
    await _ensure_indexes(_state.db)


async def _ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    await db["users"].create_index("email", unique=True)
    await db["users"].create_index("google_id", unique=True, sparse=True)
    await db["chat_sessions"].create_index([("user_id", 1), ("updated_at", -1)])
    await db["messages"].create_index([("session_id", 1), ("ts", 1)])
    await db["session_topics"].create_index([("session_id", 1), ("user_id", 1)])
    await db["session_topics"].create_index([("session_id", 1), ("name_key", 1)], unique=True)
    await db["messages"].create_index([("session_id", 1), ("topic_id", 1), ("ts", 1)])
    await db["messages"].create_index([("turn_id", 1)])
    logger.info("MongoDB indexes ensured")


async def close_mongo() -> None:
    if _state.client is not None:
        _state.client.close()
        _state.client = None
        _state.db = None
        logger.info("MongoDB connection closed")


def get_db() -> AsyncIOMotorDatabase:
    if _state.db is None:
        raise RuntimeError("MongoDB is not initialized. Did the app startup run?")
    return _state.db
