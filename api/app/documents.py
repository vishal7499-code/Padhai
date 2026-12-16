"""Upload notes books (PDF) and list them. Upload/delete need the admin key."""
import os
import time

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai import AIError, embed_texts
from app.db import engine
from app.ingest import chunk_pdf
from app.models import Chunk, Document

router = APIRouter(prefix="/api/documents", tags=["documents"])
MAX_MB = 20


def log(message: str) -> None:
    """Progress message in the terminal (flush=True shows it immediately)."""
    print(f"[upload {time.strftime('%H:%M:%S')}] {message}", flush=True)


def get_db():
    """One database session per request (closed automatically)."""
    with Session(engine) as session:
        yield session


def require_admin(x_admin_key: str | None = Header(default=None)):
    """Only the teacher (who knows ADMIN_KEY) can upload or delete books."""
    key = os.getenv("ADMIN_KEY")
    if not key or x_admin_key != key:
        raise HTTPException(status_code=401, detail="Admin key required")


@router.post("", status_code=201, dependencies=[Depends(require_admin)])
def upload_document(
    file: UploadFile = File(...),
    title: str = Form(...),
    course: str = Form(...),
    db: Session = Depends(get_db),
):
    """PDF → chunks with page numbers → Gemini embeddings → saved in PostgreSQL."""
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(400, "Please upload a PDF file")
    data = file.file.read()
    log(f"1. received {file.filename}, {len(data) // 1024} KB")
    if len(data) > MAX_MB * 1024 * 1024:
        raise HTTPException(400, f"The PDF is larger than {MAX_MB} MB")

    try:
        pages, chunks = chunk_pdf(data)
    except Exception as err:
        log(f"PDF read error: {err}")
        raise HTTPException(400, "Could not read this PDF")
    log(f"2. read {pages} pages -> {len(chunks)} chunks")
    if not chunks:
        raise HTTPException(400, "No text found in this PDF. Is it a scanned image?")

    doc = Document(
        title=title.strip()[:200],
        course=course.strip().upper()[:50],
        filename=(file.filename or "notes.pdf")[:255],
        pages=pages,
        status="processing",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    log(f"3. saved document id={doc.id}, creating embeddings...")

    try:
        vectors = embed_texts([c.text for c in chunks])
    except AIError as err:
        log(f"Embedding error: {err}")
        doc.status = "failed"
        db.commit()
        raise HTTPException(503, str(err))

    log("4. embeddings done, saving chunks...")
    db.add_all(
        Chunk(document_id=doc.id, page=c.page, position=c.position, text=c.text, embedding=v)
        for c, v in zip(chunks, vectors)
    )
    doc.status = "ready"
    db.commit()
    log(f"5. finished: {len(chunks)} chunks saved")
    return {"id": doc.id, "title": doc.title, "course": doc.course, "pages": pages, "chunks": len(chunks), "status": doc.status}


@router.get("")
def list_documents(db: Session = Depends(get_db)):
    """All books with their number of chunks."""
    rows = db.execute(
        select(Document, func.count(Chunk.id))
        .outerjoin(Chunk)
        .group_by(Document.id)
        .order_by(Document.created_at.desc())
    ).all()
    return [
        {"id": d.id, "title": d.title, "course": d.course, "pages": d.pages, "chunks": n, "status": d.status, "created_at": d.created_at}
        for d, n in rows
    ]


@router.delete("/{doc_id}", dependencies=[Depends(require_admin)])
def delete_document(doc_id: int, db: Session = Depends(get_db)):
    """Deletes a book and all its chunks."""
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(404, "Document not found")
    db.delete(doc)
    db.commit()
    return {"deleted": doc_id}