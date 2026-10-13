import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.analytics import init_analytics
from app.config import settings
from app.database import close_mongo, connect_to_mongo
from app.routes.analytics import router as analytics_router
from app.routes.auth import router as auth_router
from app.routes.chat import router as chat_router
from app.routes.feedback import router as feedback_router
from app.routes.health import router as health_router
from app.services.llama_service import check_ollama_ready
from app.services.vector_service import init_vector_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s (env=%s)", settings.app_name, settings.app_env)
    await connect_to_mongo()
    await check_ollama_ready()
    await init_vector_db()
    await init_analytics()
    yield
    await close_mongo()


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(feedback_router)
app.include_router(analytics_router)


@app.get("/")
async def root() -> dict:
    return {"app": settings.app_name, "env": settings.app_env}
