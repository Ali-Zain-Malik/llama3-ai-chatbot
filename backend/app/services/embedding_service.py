import logging
from typing import Any

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class EmbeddingError(Exception):
    pass


async def get_embedding(text: str) -> list[float]:
    """Generate a dense vector embedding using Ollama nomic-embed-text.

    Args:
        text: String content to embed.

    Returns:
        A list of floats representing the embedding vector (768 dimensions for nomic-embed-text).
    """
    clean_text = text.strip()
    if not clean_text:
        # Return zero vector if text is completely empty
        return [0.0] * 768

    url = f"{settings.ollama_url.rstrip('/')}/api/embeddings"
    payload = {
        "model": settings.ollama_embed_model,
        "prompt": clean_text[:8000],  # Guard against massive strings exceeding context
    }
    timeout = httpx.Timeout(connect=5.0, read=60.0, write=10.0, pool=5.0)

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code != 200:
                body = resp.text[:200]
                raise EmbeddingError(f"Ollama embeddings returned {resp.status_code}: {body!r}")
            data: dict[str, Any] = resp.json()
            embedding = data.get("embedding")
            if not embedding or not isinstance(embedding, list):
                raise EmbeddingError(f"Malformed embedding response from Ollama: {data}")
            return [float(x) for x in embedding]
    except httpx.HTTPError as exc:
        logger.error("Failed to generate embedding from Ollama: %s", exc)
        raise EmbeddingError(f"Cannot reach Ollama embedding service: {exc}") from exc


async def get_embeddings_batch(texts: list[str]) -> list[list[float]]:
    """Generate embeddings for a list of text strings sequentially or in bounded batches."""
    results: list[list[float]] = []
    for t in texts:
        results.append(await get_embedding(t))
    return results


def chunk_text(text: str, max_chars: int = 1200, overlap: int = 150) -> list[str]:
    """Split long text into overlapping chunks to preserve semantic granularity in embeddings.

    Short texts (<= max_chars) are returned as a single-element list.
    Longer texts are split preferentially on paragraph or sentence boundaries.
    """
    clean = text.strip()
    if not clean:
        return []
    if len(clean) <= max_chars:
        return [clean]

    chunks: list[str] = []
    start = 0
    length = len(clean)

    while start < length:
        end = min(start + max_chars, length)
        if end < length:
            # Try to break at a newline or period within the last 25% of the window
            search_start = start + int(max_chars * 0.75)
            newline_pos = clean.rfind("\n", search_start, end)
            period_pos = clean.rfind(". ", search_start, end)
            break_pos = max(newline_pos, period_pos)
            if break_pos > search_start:
                end = break_pos + 1

        chunk = clean[start:end].strip()
        if chunk:
            chunks.append(chunk)

        if end >= length:
            break
        start = max(start + 1, end - overlap)

    return chunks


