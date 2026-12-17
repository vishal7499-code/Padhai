"""Quiz generator: makes MCQs from the notes, then checks every question before sending it."""
from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy.orm import Session

from app.ai import generate_json
from app.answer import MIN_SCORE, detect_language
from app.search import search_chunks


class QuizQuestion(BaseModel):
    """One MCQ. Pydantic rejects anything that does not match these rules."""

    question: str = Field(min_length=5, max_length=400)
    options: list[str] = Field(min_length=4, max_length=4)
    correct: int = Field(ge=0, le=3)  # index of the right option (0-3)
    explanation: str = Field(min_length=3, max_length=500)
    source: int = Field(ge=1)  # which source the question came from

    @field_validator("options")
    @classmethod
    def options_must_differ(cls, options: list[str]) -> list[str]:
        cleaned = [o.strip() for o in options]
        if any(not o for o in cleaned) or len({o.lower() for o in cleaned}) != 4:
            raise ValueError("options must be 4 different, non-empty answers")
        return cleaned


SYSTEM = """You are PadhAI, a computer teacher at ACME Computer Institute, Gwalior, making a practice quiz for beginner students.
Rules:
- Make multiple-choice questions ONLY from facts in the SOURCES. Never use outside knowledge.
- Each question has exactly 4 options and exactly one correct answer.
- Wrong options must be believable but clearly wrong according to the SOURCES.
- Do not repeat a question. Mix easy and medium questions.
- "correct" is the index (0, 1, 2 or 3) of the right option. Put the right option in different positions across questions.
- "explanation" says in one short sentence why the answer is right.
- "source" is the number of the source the question is based on.
- Write questions, options and explanations ONLY in the language given as QUIZ LANGUAGE.
Return JSON only: {"questions": [{"question": str, "options": [str, str, str, str], "correct": int, "explanation": str, "source": int}]}"""


def generate_quiz(db: Session, topic: str, count: int = 5, course: str | None = None) -> dict:
    hits = search_chunks(db, topic, course, k=8)
    sources = [h for h in hits if h.score >= MIN_SCORE]
    if not sources:
        return {"topic": topic, "questions": [], "message": "This topic was not found in your notes."}

    context = "\n\n".join(f"[{i}] (page {s.page})\n{s.text}" for i, s in enumerate(sources, start=1))
    prompt = (
        f"SOURCES:\n{context}\n\nTOPIC: {topic}\n"
        f"NUMBER OF QUESTIONS: {count}\nQUIZ LANGUAGE: {detect_language(topic)}"
    )
    out = generate_json(SYSTEM, prompt, max_tokens=4096)

    questions = []
    seen = set()
    for raw in out.get("questions", []) if isinstance(out, dict) else []:
        try:
            q = QuizQuestion.model_validate(raw)
        except ValidationError:
            continue  # skip broken questions instead of showing them to students
        if q.source > len(sources) or q.question.lower() in seen:
            continue
        seen.add(q.question.lower())
        s = sources[q.source - 1]
        questions.append({**q.model_dump(exclude={"source"}), "page": s.page, "document": s.document})
        if len(questions) == count:
            break

    return {"topic": topic, "questions": questions, "message": "" if questions else "Could not make a quiz. Please try again."}
    

def public_questions(questions: list[dict]) -> list[dict]:
    """What the student sees before submitting: no correct answers, no explanations."""
    return [{"question": q["question"], "options": q["options"]} for q in questions]


def grade(questions: list[dict], answers: list[int | None]) -> tuple[int, list[dict]]:
    """Checks the answers on the server. Returns (score, result for each question)."""
    results = []
    for i, q in enumerate(questions):
        picked = answers[i] if i < len(answers) else None
        results.append(
            {
                "question": q["question"],
                "picked": picked,
                "correct": q["correct"],
                "is_correct": picked == q["correct"],
                "explanation": q["explanation"],
                "page": q["page"],
            }
        )
    return sum(r["is_correct"] for r in results), results