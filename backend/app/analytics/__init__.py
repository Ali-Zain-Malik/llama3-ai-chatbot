"""Analytics module.

Initialized at startup via `init_analytics()` (called from app.main.lifespan).
Endpoints live in `app.routes.analytics`; data processing helpers live in
sibling modules under this package.
"""
import logging

from app.database import get_db
from app.models.feedback import FEEDBACK_COLLECTION

logger = logging.getLogger(__name__)


async def init_analytics() -> None:
    """Initialize the analytics module at backend startup.

    Verifies the analytics dependency stack (pandas, scikit-learn, plotly)
    is importable, then ensures the MongoDB indexes the analytics queries
    rely on are in place.
    """
    try:
        import pandas  # noqa: F401
        import sklearn  # noqa: F401
        import plotly  # noqa: F401
    except ImportError as exc:
        logger.warning(
            "Analytics dependency missing: %s — analytics endpoints will fail. "
            "Install with: pip install -r requirements.txt",
            exc,
        )
        return

    db = get_db()
    await db[FEEDBACK_COLLECTION].create_index("message_id", unique=True)
    await db[FEEDBACK_COLLECTION].create_index("session_id")
    await db[FEEDBACK_COLLECTION].create_index("created_at")

    logger.info("Analytics module initialized (pandas, scikit-learn, plotly)")
