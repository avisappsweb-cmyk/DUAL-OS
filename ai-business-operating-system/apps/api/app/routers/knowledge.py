from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import AuthContext, get_current_context, require_roles
from ..models import KnowledgeDocument
from ..schemas import KnowledgeUpdate
from ..services.knowledge import search_knowledge, store_document
from ..utils import as_dict, audit

router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])
writer = require_roles("owner", "admin")


def owned_document(db: Session, business_id: str, document_id: str) -> KnowledgeDocument:
    document = db.get(KnowledgeDocument, document_id)
    if not document or document.business_id != business_id:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


@router.post("/documents", status_code=201)
async def upload_document(file: UploadFile = File(...), context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    data = await file.read()
    try:
        document = store_document(db, context.business.id, context.user.id, file.filename or "document", file.content_type or "", data)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    audit(db, context.business.id, context.user.id, "knowledge.uploaded", "knowledge_document", document.id, {"status": document.status})
    db.commit()
    return as_dict(document)


@router.get("/documents")
def list_documents(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    documents = db.scalars(select(KnowledgeDocument).where(KnowledgeDocument.business_id == context.business.id).order_by(KnowledgeDocument.created_at.desc())).all()
    return [{key: value for key, value in as_dict(document).items() if key not in {"storage_path", "text_content"}} for document in documents]


@router.get("/documents/search")
def search_documents(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db), query: str = ""):
    return search_knowledge(db, context.business.id, query)


@router.get("/documents/{document_id}")
def get_document(document_id: str, context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    document = owned_document(db, context.business.id, document_id)
    return {key: value for key, value in as_dict(document).items() if key != "storage_path"}


@router.patch("/documents/{document_id}")
def update_document(document_id: str, payload: KnowledgeUpdate, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    document = owned_document(db, context.business.id, document_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(document, field, value)
    if payload.text_content is not None:
        document.status = "ready" if payload.text_content.strip() else "empty"
    audit(db, context.business.id, context.user.id, "knowledge.updated", "knowledge_document", document.id)
    db.commit()
    return {key: value for key, value in as_dict(document).items() if key != "storage_path"}


@router.delete("/documents/{document_id}")
def delete_document(document_id: str, context: AuthContext = Depends(require_roles("owner")), db: Session = Depends(get_db)):
    document = owned_document(db, context.business.id, document_id)
    path = Path(document.storage_path)
    if path.exists():
        path.unlink()
    audit(db, context.business.id, context.user.id, "knowledge.deleted", "knowledge_document", document.id)
    db.delete(document)
    db.commit()
    return {"status": "deleted"}
