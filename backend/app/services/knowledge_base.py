import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text

from app.config import settings
from app.models.article import FAQArticle, ArticleChunk, ArticleStatus
from app.services.embedding import embed_query, embed_texts, chunk_text


@dataclass
class SearchResult:
    chunk: ArticleChunk
    article: FAQArticle
    score: float


async def index_article(article: FAQArticle, db: AsyncSession) -> None:
    """Chunk, embed, and store an article's content in pgvector."""
    # Remove old chunks for this article
    existing = await db.execute(select(ArticleChunk).where(ArticleChunk.article_id == article.id))
    for chunk in existing.scalars().all():
        await db.delete(chunk)

    # Build full text: title + content + steps
    full_text = f"{article.title}\n\n{article.content}"
    if article.steps:
        full_text += "\n\nSteps:\n" + "\n".join(f"- {s}" for s in article.steps)

    chunks = chunk_text(full_text)
    if not chunks:
        return

    embeddings = await embed_texts(chunks)

    for idx, (chunk_text_str, embedding) in enumerate(zip(chunks, embeddings)):
        chunk = ArticleChunk(
            article_id=article.id,
            chunk_text=chunk_text_str,
            embedding=embedding,
            source_type="faq_article",
            chunk_index=idx,
            chunk_metadata={
                "article_title": article.title,
                "category": article.category,
                "context_tags": article.context_tags or [],
                "is_troubleshooting": article.is_troubleshooting,
            },
            status=ArticleStatus.PUBLISHED if article.status == ArticleStatus.PUBLISHED else ArticleStatus.DRAFT,
        )
        db.add(chunk)

    await db.flush()


async def search(
    query: str,
    db: AsyncSession,
    top_k: int | None = None,
    context_tag: str | None = None,
) -> list[SearchResult]:
    """Retrieve top-k most relevant chunks using cosine similarity."""
    k = top_k or settings.MAX_RETRIEVED_CHUNKS
    query_embedding = await embed_query(query)

    embedding_str = str(query_embedding)
    if context_tag:
        stmt = text("""
            SELECT ac.id AS chunk_id,
                   1 - (ac.embedding <=> CAST(:embedding AS vector)) AS score
            FROM article_chunks ac
            JOIN faq_articles fa ON fa.id = ac.article_id
            WHERE ac.status = 'PUBLISHED'
              AND fa.status = 'PUBLISHED'
              AND fa.context_tags::text LIKE :tag_like
            ORDER BY ac.embedding <=> CAST(:embedding AS vector)
            LIMIT :limit
        """)
        params = {"embedding": embedding_str, "tag_like": f'%"{context_tag}"%', "limit": k}
    else:
        stmt = text("""
            SELECT ac.id AS chunk_id,
                   1 - (ac.embedding <=> CAST(:embedding AS vector)) AS score
            FROM article_chunks ac
            JOIN faq_articles fa ON fa.id = ac.article_id
            WHERE ac.status = 'PUBLISHED'
              AND fa.status = 'PUBLISHED'
            ORDER BY ac.embedding <=> CAST(:embedding AS vector)
            LIMIT :limit
        """)
        params = {"embedding": embedding_str, "limit": k}

    rows = await db.execute(stmt, params)
    rows = rows.fetchall()

    results: list[SearchResult] = []
    for row in rows:
        chunk_result = await db.execute(select(ArticleChunk).where(ArticleChunk.id == row.chunk_id))
        chunk = chunk_result.scalar_one_or_none()
        if not chunk or not chunk.article_id:
            continue
        article_result = await db.execute(select(FAQArticle).where(FAQArticle.id == chunk.article_id))
        article = article_result.scalar_one_or_none()
        if not article:
            continue
        results.append(SearchResult(chunk=chunk, article=article, score=float(row.score)))

    return results


def classify_confidence(score: float) -> str:
    """Return HIGH, LOW, or NONE based on score vs configured thresholds."""
    if score >= settings.CONFIDENCE_THRESHOLD:
        return "HIGH"
    if score >= settings.CONFIDENCE_THRESHOLD * 0.7:
        return "LOW"
    return "NONE"
