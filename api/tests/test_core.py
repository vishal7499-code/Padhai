"""Fast tests for PadhAI's core logic. No database, no internet, no Gemini key needed."""
import pytest
from pydantic import ValidationError

from app.answer import _fix_brackets, _renumber, detect_language
from app.ingest import clean_page, repeated_lines, split_text, CHUNK_SIZE
from app.quiz import QuizQuestion, grade, public_questions


# ---------- Language detection ----------
@pytest.mark.parametrize(
    "question, expected",
    [
        ("what is copilot", "English"),
        ("Tell me about Copilot", "English"),
        ("Copilot kya hai?", "Hinglish"),
        ("Word me table kaise banaye", "Hinglish"),
        ("कॉपायलट क्या है", "Hindi"),
    ],
)
def test_detect_language(question, expected):
    assert detect_language(question).startswith(expected)


# ---------- Citations ----------
def test_fix_brackets_closes_hindi_full_stop():
    assert _fix_brackets("सुधारें [1।") == "सुधारें [1]।"
    assert _fix_brackets("end [2") == "end [2]"
    assert _fix_brackets("ok [1] and [1, 2]") == "ok [1] and [1, 2]"


def test_renumber_starts_at_one_and_drops_unknown():
    answer = "A [4]. B [1]. Both [1, 4]. Bad [9]."
    assert _renumber(answer, [4, 1]) == "A [1]. B [2]. Both [1, 2]. Bad."


# ---------- PDF chunking ----------
def test_repeated_header_is_removed_but_table_marks_stay():
    pages = [f"BCC Notes  |  MS Word\nPage text {i}\n✓\n—" for i in range(6)]
    skip = repeated_lines(pages)
    assert "BCC Notes  |  MS Word" in skip
    assert "✓" not in skip
    assert clean_page(pages[0], skip) == "Page text 0 ✓ —"


def test_clean_page_drops_bare_page_numbers():
    assert clean_page("Hello\n12\nworld", set()) == "Hello world"


def test_split_text_respects_size_and_overlaps():
    text = "यह एक वाक्य है। This is a sentence about Word. " * 80
    parts = split_text(text)
    assert len(parts) > 1
    assert all(len(p) <= CHUNK_SIZE for p in parts)
    # the start of each chunk repeats some words from the end of the previous one
    assert parts[1].split()[0] in parts[0]


def test_short_text_is_one_chunk():
    assert split_text("Short note.") == ["Short note."]


# ---------- Quiz checks ----------
def good_question(**changes):
    q = {"question": "What is Copilot?", "options": ["A", "B", "C", "D"], "correct": 1, "explanation": "Because.", "source": 1}
    q.update(changes)
    return q


def test_valid_question_passes():
    assert QuizQuestion.model_validate(good_question()).correct == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"options": ["A", "A", "B", "C"]},  # repeated option
        {"options": ["A", "B", "C"]},  # only 3 options
        {"correct": 5},  # index out of range
        {"options": ["A", "B", "", "D"]},  # empty option
    ],
)
def test_broken_questions_are_rejected(changes):
    with pytest.raises(ValidationError):
        QuizQuestion.model_validate(good_question(**changes))


QUESTIONS = [
    {"question": "Q1", "options": ["A", "B", "C", "D"], "correct": 1, "explanation": "e1", "page": 12, "document": "d"},
    {"question": "Q2", "options": ["A", "B", "C", "D"], "correct": 0, "explanation": "e2", "page": 36, "document": "d"},
]


def test_public_questions_hide_answers():
    for q in public_questions(QUESTIONS):
        assert set(q) == {"question", "options"}


def test_grade_counts_score_and_marks_wrong_pages():
    score, results = grade(QUESTIONS, [1, 3])
    assert score == 1
    assert [r["is_correct"] for r in results] == [True, False]
    assert results[1]["page"] == 36


def test_unanswered_question_is_wrong():
    score, _ = grade(QUESTIONS, [None, None])
    assert score == 0
