"""
Document ingestion pipeline for legacy files.
Supports PDF, DOCX, XLSX, PPTX, TXT.
Chunks, embeds, and stores in pgvector under pending_review status.
"""
import io
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.article import ArticleChunk, ArticleStatus
from app.models.ingested_document import IngestedDocument, DocumentStatus
from app.services.embedding import embed_texts, chunk_text


def _extract_pdf(content: bytes) -> str:
    import pdfplumber
    text_parts = []
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                text_parts.append(text)
    return "\n\n".join(text_parts)


def _extract_docx(content: bytes) -> str:
    from docx import Document
    doc = Document(io.BytesIO(content))
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip())


def _extract_xlsx(content: bytes) -> str:
    import pandas as pd
    dfs = pd.read_excel(io.BytesIO(content), sheet_name=None, engine="openpyxl")
    parts = []
    for sheet_name, df in dfs.items():
        parts.append(f"Sheet: {sheet_name}")
        parts.append(df.to_string(index=False))
    return "\n\n".join(parts)


def _extract_pptx(content: bytes) -> str:
    from pptx import Presentation
    prs = Presentation(io.BytesIO(content))
    parts = []
    for slide_num, slide in enumerate(prs.slides, 1):
        slide_text = []
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text.strip():
                slide_text.append(shape.text)
        if slide_text:
            parts.append(f"Slide {slide_num}:\n" + "\n".join(slide_text))
    return "\n\n".join(parts)


def _extract_text(content: bytes) -> str:
    return content.decode("utf-8", errors="replace")


EXTRACTORS = {
    ".pdf": _extract_pdf,
    ".docx": _extract_docx,
    ".xlsx": _extract_xlsx,
    ".xls": _extract_xlsx,
    ".pptx": _extract_pptx,
    ".txt": _extract_text,
    ".md": _extract_text,
}


async def ingest_document(
    filename: str,
    content: bytes,
    uploaded_by: uuid.UUID,
    context_tags: list[str],
    category: str,
    db: AsyncSession,
    review_cycle_days: int = 90,
) -> IngestedDocument:
    ext = Path(filename).suffix.lower()
    extractor = EXTRACTORS.get(ext)
    if not extractor:
        raise ValueError(f"Unsupported file type: {ext}")

    raw_text = extractor(content)
    if not raw_text.strip():
        raise ValueError("No text could be extracted from the document.")

    doc = IngestedDocument(
        filename=filename,
        source_type=ext.lstrip("."),
        file_size_bytes=len(content),
        context_tags=context_tags,
        category=category,
        status=DocumentStatus.PROCESSING,
        uploaded_by=uploaded_by,
        review_cycle_days=review_cycle_days,
        review_due_date=datetime.utcnow() + timedelta(days=review_cycle_days),
    )
    db.add(doc)
    await db.flush()

    chunks = chunk_text(raw_text)
    embeddings = await embed_texts(chunks)

    for idx, (text, embedding) in enumerate(zip(chunks, embeddings)):
        chunk = ArticleChunk(
            article_id=None,
            chunk_text=text,
            embedding=embedding,
            source_file=filename,
            source_type=ext.lstrip("."),
            chunk_index=idx,
            chunk_metadata={
                "document_id": str(doc.id),
                "filename": filename,
                "context_tags": context_tags,
                "category": category,
            },
            status=ArticleStatus.PENDING_REVIEW,
        )
        db.add(chunk)

    doc.total_chunks = len(chunks)
    doc.status = DocumentStatus.PENDING_REVIEW
    await db.flush()
    return doc


async def approve_document_chunks(doc_id: uuid.UUID, reviewer_id: uuid.UUID, db: AsyncSession) -> int:
    """Publish all chunks for a document — makes them searchable."""
    from sqlalchemy import select
    result = await db.execute(
        select(ArticleChunk).where(
            ArticleChunk.chunk_metadata["document_id"].astext == str(doc_id),
            ArticleChunk.status == ArticleStatus.PENDING_REVIEW,
        )
    )
    chunks = result.scalars().all()
    for chunk in chunks:
        chunk.status = ArticleStatus.PUBLISHED

    doc_result = await db.execute(
        select(IngestedDocument).where(IngestedDocument.id == doc_id)
    )
    doc = doc_result.scalar_one_or_none()
    if doc:
        doc.status = DocumentStatus.PUBLISHED
        doc.reviewed_by = reviewer_id
        doc.approved_chunks = len(chunks)

    await db.flush()
    return len(chunks)
