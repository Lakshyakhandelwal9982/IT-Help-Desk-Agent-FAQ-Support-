import asyncio
import time
import logging
from collections import OrderedDict

import voyageai

from app.config import settings

logger = logging.getLogger(__name__)

_client: voyageai.Client | None = None

# In-memory LRU cache for query embeddings — 200 most recent, per-process
_query_cache: OrderedDict[str, list[float]] = OrderedDict()
_CACHE_MAX = 200


def _cache_get(query: str) -> list[float] | None:
    v = _query_cache.get(query)
    if v is not None:
        _query_cache.move_to_end(query)
    return v


def _cache_put(query: str, vec: list[float]) -> None:
    _query_cache[query] = vec
    _query_cache.move_to_end(query)
    while len(_query_cache) > _CACHE_MAX:
        _query_cache.popitem(last=False)


def _get_client() -> voyageai.Client:
    global _client
    if _client is None:
        _client = voyageai.Client(api_key=settings.VOYAGE_API_KEY)
    return _client


def _embed_with_retry(fn, *args, max_retries: int = 4) -> any:
    """Retry on rate limit with exponential backoff."""
    delay = 22
    for attempt in range(max_retries):
        try:
            return fn(*args)
        except voyageai.error.RateLimitError:
            if attempt == max_retries - 1:
                raise
            logger.warning("Voyage AI rate limit hit, retrying in %ds (attempt %d/%d)", delay, attempt + 1, max_retries)
            time.sleep(delay)
            delay = min(delay * 2, 120)


def embed_texts_sync(texts: list[str]) -> list[list[float]]:
    client = _get_client()
    result = _embed_with_retry(
        lambda: client.embed(texts, model=settings.EMBEDDING_MODEL, input_type="document")
    )
    return result.embeddings


def embed_query_sync(query: str) -> list[float]:
    cached = _cache_get(query)
    if cached is not None:
        return cached
    client = _get_client()
    result = _embed_with_retry(
        lambda: client.embed([query], model=settings.EMBEDDING_MODEL, input_type="query")
    )
    vec = result.embeddings[0]
    _cache_put(query, vec)
    return vec


async def embed_texts(texts: list[str]) -> list[list[float]]:
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, embed_texts_sync, texts)


async def embed_query(query: str) -> list[float]:
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, embed_query_sync, query)


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """Split text into overlapping token-approximate chunks by word count."""
    words = text.split()
    chunks: list[str] = []
    start = 0
    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start += chunk_size - overlap
    return chunks
