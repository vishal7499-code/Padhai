"""Study planner AGENT.

The AI decides which tools to use (check quiz results, search the notes) and in what order.
Then a second step turns what it found into a checked, structured weekly plan.
"""
import json

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import AIError, chat_with_tools, generate_json
from app.models import Attempt
from app.search import search_chunks

MAX_STEPS = 6  # safety limit: the agent can use tools at most 6 times

TOOLS = [
    {
        "functionDeclarations": [
            {
                "name": "get_quiz_results",
                "description": "Gets this student's recent quiz results: topic, score, the questions they got wrong and the page numbers to revise.",
                "parameters": {"type": "object", "properties": {}},
            },
            {
                "name": "search_notes",
                "description": "Searches the institute's notes books for a topic. Returns matching text with page numbers.",
                "parameters": {
                    "type": "object",
                    "properties": {"query": {"type": "string", "description": "The topic to look up, e.g. 'Copilot in Word'"}},
                    "required": ["query"],
                },
            },
        ]
    }
]

AGENT_SYSTEM = """You are PadhAI's study planner for a beginner computer student at ACME Computer Institute.
Your job is to collect what is needed for a revision plan:
1. First call get_quiz_results to see where the student is weak.
2. Then call search_notes for each weak topic (at most 3 topics) to find the exact pages to revise.
When you have enough information, reply with the single word DONE. Do not write the plan yourself."""

PLAN_SYSTEM = """You write a short, encouraging weekly revision plan for a beginner computer student.
Use ONLY the FINDINGS (quiz results and notes pages). Never invent page numbers or topics.
The week is Monday to Saturday. Sunday is a holiday. Saturday is quiz day: the student retakes quizzes on the weak topics.
Each day: one focus, the pages to read, and 2-3 small tasks (read, practise on computer, make notes, take a quiz).
Put the weakest topic first. If a topic scored 80% or more, only a quick revision is needed.
Write EVERY text field (summary, focus and every task) ONLY in the language given as PLAN LANGUAGE.
Be encouraging but honest about the scores: if a score is low, say kindly that this topic needs practice.
Return JSON only: {"summary": str, "weak_topics": [str], "days": [{"day": str, "focus": str, "pages": [int], "tasks": [str]}]}"""


class PlanDay(BaseModel):
    day: str = Field(min_length=2, max_length=20)
    focus: str = Field(min_length=2, max_length=150)
    pages: list[int] = Field(default_factory=list, max_length=10)
    tasks: list[str] = Field(min_length=1, max_length=4)


class StudyPlan(BaseModel):
    summary: str = Field(min_length=5, max_length=600)
    weak_topics: list[str] = Field(default_factory=list, max_length=5)
    days: list[PlanDay] = Field(min_length=1, max_length=7)


def _quiz_results(db: Session, student_key: str) -> list[dict]:
    rows = db.scalars(
        select(Attempt).where(Attempt.student_key == student_key).order_by(Attempt.created_at.desc()).limit(10)
    ).all()
    return [
        {
            "topic": a.topic,
            "score": a.score,
            "total": a.total,
            "percent": round(100 * a.score / a.total) if a.total else 0,
            "wrong": [{"question": r["question"], "page": r["page"]} for r in a.results if not r["is_correct"]],
        }
        for a in rows
    ]


def make_plan(db: Session, student_key: str, language: str = "Hinglish") -> dict:
    steps: list[str] = []      # shown to the student: what the agent did
    findings: list[dict] = []  # everything the tools returned

    def run_tool(name: str, args: dict) -> dict:
        if name == "get_quiz_results":
            steps.append("Checked your quiz results")
            return {"attempts": _quiz_results(db, student_key)}
        if name == "search_notes":
            query = str(args.get("query", "")).strip()[:200]
            if not query:
                return {"results": []}
            steps.append(f"Searched your notes for: {query}")
            hits = [h for h in search_chunks(db, query, None, k=3) if h.score >= 0.5]
            return {"results": [{"page": h.page, "text": h.text[:500]} for h in hits]}
        return {"error": f"Unknown tool {name}"}

    # ----- 1. The agent loop: the AI picks tools until it says DONE -----
    contents = [{"role": "user", "parts": [{"text": "Collect what you need for my study plan."}]}]
    for _ in range(MAX_STEPS):
        message = chat_with_tools(AGENT_SYSTEM, contents, TOOLS)
        calls = [p["functionCall"] for p in message["parts"] if "functionCall" in p]
        if not calls:
            break
        contents.append(message)  # keep the model's turn exactly as sent (needed for tool calling)
        replies = []
        for call in calls:
            name, args = call.get("name", ""), call.get("args") or {}
            result = run_tool(name, args)
            findings.append({"tool": name, "args": args, "result": result})
            replies.append({"functionResponse": {"name": name, "response": result}})
        contents.append({"role": "user", "parts": replies})

    # Safety net: the plan must always be based on real results
    if not any(f["tool"] == "get_quiz_results" for f in findings):
        findings.insert(0, {"tool": "get_quiz_results", "args": {}, "result": run_tool("get_quiz_results", {})})
    attempts = next(f["result"]["attempts"] for f in findings if f["tool"] == "get_quiz_results")
    if not attempts:
        return {"plan": None, "steps": steps, "message": "Take at least one quiz first, then I can plan your revision."}

    # ----- 2. Turn the findings into a checked, structured plan -----
    prompt = f"FINDINGS:\n{json.dumps(findings, ensure_ascii=False)[:15000]}\n\nPLAN LANGUAGE: {language}"
    raw = generate_json(PLAN_SYSTEM, prompt, max_tokens=4096)
    try:
        plan = StudyPlan.model_validate(raw)
    except ValidationError:
        raise AIError("The planner gave an unclear plan. Please try again.")

    # Keep only page numbers that really came from the quiz results or the notes search
    real_pages = {w["page"] for a in attempts for w in a["wrong"]}
    real_pages |= {r["page"] for f in findings if f["tool"] == "search_notes" for r in f["result"].get("results", [])}
    for d in plan.days:
        d.pages = [p for p in dict.fromkeys(d.pages) if p in real_pages]

    steps.append("Made your weekly plan")
    return {"plan": plan.model_dump(), "steps": steps, "message": ""}
