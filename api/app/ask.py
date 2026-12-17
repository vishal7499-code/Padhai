"""Student-facing routes: search the notes and ask questions."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai import AIError
from app.answer import answer_question
from app.quiz import generate_quiz
from app.documents import get_db
from app.search import search_chunks

router = APIRouter(prefix="/api", tags=["ask"])


@router.get("/search")
def search(
    q: str = Query(..., min_length=2, max_length=300, description="The question"),
    course: str | None = Query(None, description="Optional: BCC, CPCT, DCA..."),
    k: int = Query(5, ge=1, le=10),
    db: Session = Depends(get_db),
):
    """Shows which parts of the notes match a question best (no AI answer yet)."""
    try:
        hits = search_chunks(db, q, course, k)
    except AIError as err:
        raise HTTPException(503, str(err))
    return [
        {"page": h.page, "document": h.document, "course": h.course, "score": h.score, "text": h.text[:300]}
        for h in hits
    ]


class AskBody(BaseModel):
    question: str = Field(min_length=2, max_length=300)
    course: str | None = None


@router.post("/ask")
def ask(body: AskBody, db: Session = Depends(get_db)):
    """Answers a question from the notes, with the page numbers it used."""
    try:
        return answer_question(db, body.question.strip(), body.course)
    except AIError as err:
        raise HTTPException(503, str(err))


class QuizBody(BaseModel):
    topic: str = Field(min_length=2, max_length=100)
    count: int = Field(default=5, ge=3, le=10)
    course: str | None = None


@router.post("/quiz")
def quiz(body: QuizBody, db: Session = Depends(get_db)):
    """Makes a practice MCQ quiz on a topic, only from the notes."""
    try:
        return generate_quiz(db, body.topic.strip(), body.count, body.course)
    except AIError as err:
        raise HTTPException(503, str(err))