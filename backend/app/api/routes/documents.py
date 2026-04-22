from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from uuid import UUID
import json

from app.core.rbac import require_content_owner, require_ops_lead
from app.database import get_db
from app.models.ingested_document import IngestedDocument, DocumentStatus
from app.models.audit import AuditEventType
from app.services import audit_logger
from app.services.document_ingestion import ingest_document, approve_document_chunks

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    context_tags: str = Form(default="[]"),
    category: str = Form(default="General"),
    review_cycle_days: int = Form(default=90),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_content_owner),
):
    tags = json.loads(context_tags)
    content = await file.read()

    try:
        doc = await ingest_document(
            filename=file.filename,
            content=content,
            uploaded_by=current_user.id,
            context_tags=tags,
            category=category,
            db=db,
            review_cycle_days=review_cycle_days,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    await audit_logger.log_event(db, AuditEventType.CONTENT_SUBMITTED,
                                 user_id=current_user.id, detail=file.filename)
    await db.commit()
    return {"document_id": str(doc.id), "filename": doc.filename,
            "total_chunks": doc.total_chunks, "status": doc.status.value}


@router.get("/")
async def list_documents(
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_content_owner),
):
    q = select(IngestedDocument)
    if status:
        q = q.where(IngestedDocument.status == status)
    result = await db.execute(q.order_by(IngestedDocument.created_at.desc()))
    docs = result.scalars().all()
    return [
        {"id": str(d.id), "filename": d.filename, "status": d.status.value,
         "total_chunks": d.total_chunks, "approved_chunks": d.approved_chunks,
         "category": d.category, "context_tags": d.context_tags,
         "created_at": d.created_at.isoformat()}
        for d in docs
    ]


@router.post("/{doc_id}/approve")
async def approve_document(
    doc_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_ops_lead),
):
    result = await db.execute(select(IngestedDocument).where(IngestedDocument.id == doc_id))
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.uploaded_by == current_user.id:
        raise HTTPException(status_code=403, detail="Cannot approve your own document")

    count = await approve_document_chunks(doc_id, current_user.id, db)
    await audit_logger.log_event(db, AuditEventType.CONTENT_APPROVED,
                                 user_id=current_user.id, detail=f"doc={doc_id} chunks={count}")
    await db.commit()
    return {"status": "approved", "chunks_published": count}


@router.post("/{doc_id}/reject")
async def reject_document(
    doc_id: UUID,
    comment: str = "",
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_ops_lead),
):
    result = await db.execute(select(IngestedDocument).where(IngestedDocument.id == doc_id))
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    doc.status = DocumentStatus.REJECTED
    doc.reviewed_by = current_user.id
    doc.reviewer_comment = comment
    await audit_logger.log_event(db, AuditEventType.CONTENT_REJECTED,
                                 user_id=current_user.id, detail=f"doc={doc_id}")
    await db.commit()
    return {"status": "rejected"}
