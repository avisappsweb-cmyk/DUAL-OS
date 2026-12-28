import re
from collections import Counter
from io import BytesIO
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import KnowledgeDocument, new_id

STOP_WORDS = {"a", "an", "and", "are", "for", "in", "is", "of", "on", "or", "the", "to", "what", "when", "where", "which", "with"}


def extract_text(filename: str, content_type: str, data: bytes) -> str:
    lowered = filename.lower()
    if lowered.endswith(".pdf") or content_type == "application/pdf":
        from pypdf import PdfReader

        reader = PdfReader(BytesIO(data))
        return "\n".join(page.extract_text() or "" for page in reader.pages).strip()
    if lowered.endswith((".txt", ".md", ".csv", ".json")) or content_type.startswith("text/"):
        return data.decode("utf-8", errors="replace").strip()
    if content_type.startswith("image/") or lowered.endswith((".png", ".jpg", ".jpeg", ".webp")):
        import pytesseract
        from PIL import Image

        return pytesseract.image_to_string(Image.open(BytesIO(data))).strip()
    raise ValueError("Unsupported document type. Use PDF, TXT, MD, CSV, JSON, PNG, JPG, or WebP.")


def store_document(db: Session, business_id: str, user_id: str, filename: str, content_type: str, data: bytes) -> KnowledgeDocument:
    if len(data) > 15 * 1024 * 1024:
        raise ValueError("Document exceeds the 15 MB limit")
    document_id = new_id()
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", filename)
    directory = Path(get_settings().storage_dir) / business_id
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{document_id}-{safe_name}"
    path.write_bytes(data)
    document = KnowledgeDocument(
        id=document_id,
        business_id=business_id,
        uploaded_by=user_id,
        filename=filename,
        content_type=content_type or "application/octet-stream",
        storage_path=str(path),
        status="processing"
    )
    db.add(document)
    db.flush()
    try:
        document.text_content = extract_text(filename, content_type, data)
        document.status = "ready" if document.text_content else "empty"
    except Exception as error:
        document.status = "failed"
        document.error = str(error)[:1000]
    db.commit()
    db.refresh(document)
    return document


def search_knowledge(db: Session, business_id: str, query: str, limit: int = 5) -> list[dict]:
    documents = db.scalars(
        select(KnowledgeDocument).where(
            KnowledgeDocument.business_id == business_id,
            KnowledgeDocument.status == "ready",
            KnowledgeDocument.text_content != ""
        )
    ).all()
    query_tokens = {token for token in re.findall(r"[\w'-]+", query.lower()) if token not in STOP_WORDS}
    results = []
    for document in documents:
        tokens = Counter(token for token in re.findall(r"[\w'-]+", document.text_content.lower()) if token not in STOP_WORDS)
        score = sum(min(tokens[token], 5) for token in query_tokens)
        if not query_tokens or score > 0:
            excerpt = document.text_content[:700]
            results.append({"id": document.id, "filename": document.filename, "score": score, "excerpt": excerpt})
    results.sort(key=lambda item: (-item["score"], item["filename"]))
    return results[:limit]


def product_context(db: Session, business_id: str) -> str:
    from ..models import Product

    products = db.scalars(select(Product).where(Product.business_id == business_id, Product.active.is_(True))).all()
    if not products:
        return "No active products have been configured."
    return "\n".join(
        f"- {product.name}: {product.description or 'No description'}; price {product.price_cents / 100:.2f} {product.currency}"
        for product in products
    )
