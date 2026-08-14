import json as _json
import logging
from typing import AsyncGenerator

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class LlamaError(Exception):
    pass


async def check_ollama_ready() -> None:
    """Probe Ollama at startup and log whether the configured model is available.

    Does not raise — a missing Ollama or model only logs a warning so the
    backend still boots and the issue is visible at chat-time too.
    """
    url = f"{settings.ollama_url.rstrip('/')}/api/tags"
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(url)
    except httpx.HTTPError as exc:
        logger.warning("Ollama not reachable at %s (%s) — chat will fail until it is up",
                       settings.ollama_url, exc)
        return

    if resp.status_code != 200:
        logger.warning("Ollama at %s returned %d — chat will fail until this is fixed",
                       settings.ollama_url, resp.status_code)
        return

    models = [m.get("name", "") for m in (resp.json().get("models") or [])]
    wanted = settings.ollama_model
    if any(m == wanted or m.startswith(f"{wanted}:") for m in models):
        logger.info("Ollama ready at %s with model '%s'", settings.ollama_url, wanted)
    else:
        logger.warning(
            "Ollama is reachable but model '%s' is not pulled. Run: ollama pull %s. "
            "Available models: %s",
            wanted, wanted, models or "<none>",
        )


async def stream_chat_complete(history: list[dict]) -> AsyncGenerator[str, None]:
    """Yields text tokens from Ollama one chunk at a time (streaming).

    `history` is a list of {role, content} dicts in chronological order.
    Yields each token string as it arrives.
    Raises LlamaError on network / protocol failure.
    """
    url = f"{settings.ollama_url.rstrip('/')}/api/chat"
    payload = {"model": settings.ollama_model, "messages": history, "stream": True}
    timeout = httpx.Timeout(connect=10.0, read=300.0, write=30.0, pool=10.0)

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream("POST", url, json=payload) as resp:
                if resp.status_code != 200:
                    body = await resp.aread()
                    raise LlamaError(f"Ollama returned {resp.status_code}: {body[:200]!r}")
                async for line in resp.aiter_lines():
                    if not line:
                        continue
                    try:
                        chunk = _json.loads(line)
                    except _json.JSONDecodeError:
                        continue
                    token = (chunk.get("message") or {}).get("content", "")
                    if token:
                        yield token
                    if chunk.get("done"):
                        break
    except httpx.HTTPError as exc:
        raise LlamaError(f"cannot reach Ollama: {exc}") from exc
