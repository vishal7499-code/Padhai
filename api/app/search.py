"""Finds the chunks of the notes that are closest in meaning to a question (vector search)."""
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import embed_query
from app.models import Chunk, Document


@dataclass
class Hit:
    chunk_id: int
    document: str
    course: str
    page: int
    text: str
    score: float  # similarity, 0 to 1 (higher = closer meaning)


def search_chunks(db: Session, question: str, course: str | None = None, k: int = 5) -> list[Hit]:
    """Embeds the question, then asks PostgreSQL (pgvector) for the k closest chunks."""
    qv = embed_query(question)
    distance = Chunk.embedding.cosine_distance(qv)  # 0 = same meaning, 2 = opposite
    stmt = (
        select(Chunk.id, Chunk.page, Chunk.text, Document.title, Document.course, distance.label("distance"))
        .join(Document, Chunk.document_id == Document.id)
        .where(Document.status == "ready")
        .order_by(distance)
        .limit(k)
    )
    if course:
        stmt = stmt.where(Document.course == course.strip().upper())
    return [
        Hit(chunk_id=r.id, document=r.title, course=r.course, page=r.page, text=r.text, score=round(1 - r.distance, 3))
        for r in db.execute(stmt)
    ]