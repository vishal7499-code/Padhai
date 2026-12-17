"""Student-facing routes: search, ask, quizzes and progress."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import AIError
from app.answer import answer_question
from app.documents import get_db
from app.models import Attempt, Quiz
from app.planner import make_plan
from app.quiz import generate_quiz, grade, public_questions
from app.search import search_chunks

router = APIRouter(prefix="/api", tags=["ask"])

# Anonymous student ID made by the browser (letters, numbers and '-'), until real login is added
STUDENT_KEY = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9-]+$")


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
    """Makes a quiz from the notes. Saves it, and sends the questions WITHOUT the answers."""
    try:
        made = generate_quiz(db, body.topic.strip(), body.count, body.course)
    except AIError as err:
        raise HTTPException(503, str(err))
    if not made["questions"]:
        return {"quiz_id": None, "topic": made["topic"], "questions": [], "message": made["message"]}

    saved = Quiz(topic=made["topic"], questions=made["questions"])
    db.add(saved)
    db.commit()
    return {"quiz_id": saved.id, "topic": saved.topic, "questions": public_questions(made["questions"]), "message": ""}


class SubmitBody(BaseModel):
    student_key: str = STUDENT_KEY
    answers: list[int | None] = Field(max_length=10)


@router.post("/quiz/{quiz_id}/submit")
def submit_quiz(quiz_id: int, body: SubmitBody, db: Session = Depends(get_db)):
    """Grades the answers on the server, saves the attempt, then reveals the right answers."""
    saved = db.get(Quiz, quiz_id)
    if not saved:
        raise HTTPException(404, "Quiz not found")
    if len(body.answers) != len(saved.questions):
        raise HTTPException(400, "Please answer every question")

    score, results = grade(saved.questions, body.answers)
    db.add(
        Attempt(
            quiz_id=saved.id,
            student_key=body.student_key,
            topic=saved.topic,
            score=score,
            total=len(results),
            results=[{"is_correct": r["is_correct"], "page": r["page"], "question": r["question"]} for r in results],
        )
    )
    db.commit()
    return {"score": score, "total": len(results), "results": results}


@router.get("/progress/{student_key}")
def progress(student_key: str, db: Session = Depends(get_db)):
    """A student's last 20 quiz attempts (newest first)."""
    rows = db.scalars(
        select(Attempt).where(Attempt.student_key == student_key).order_by(Attempt.created_at.desc()).limit(20)
    ).all()
    return [
        {
            "topic": a.topic,
            "score": a.score,
            "total": a.total,
            "date": a.created_at,
            "wrong_pages": sorted({r["page"] for r in a.results if not r["is_correct"]}),
        }
        for a in rows
    ]


class PlanBody(BaseModel):
    student_key: str = STUDENT_KEY
    language: Literal["English", "Hinglish", "Hindi"] = "Hinglish"


@router.post("/plan")
def plan(body: PlanBody, db: Session = Depends(get_db)):
    """The study planner agent: checks quiz results, searches the notes, returns a weekly plan."""
    try:
        return make_plan(db, body.student_key, body.language)
    except AIError as err:
        raise HTTPException(503, str(err))
