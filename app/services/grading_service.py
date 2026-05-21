import difflib
import logging
from typing import Dict, List

logger = logging.getLogger(__name__)


def grade(
    student_answers: List[Dict],
    correct_answers: List[Dict],
) -> Dict:
    """Compare student answers against correct answers, return scoring result.

    correct_answers format: [{"number": 1, "answer": "A", "score": 5, "type": "choice"}, ...]
    student_answers format: [{"number": 1, "answer": "A"}, ...]

    Returns: {"total_score": float, "max_score": float, "per_question": [...]}
    """
    correct_map = {q["number"]: q for q in correct_answers}
    student_map = {q["number"]: q for q in student_answers}

    total_score = 0.0
    max_score = sum(q.get("score", 0) for q in correct_map.values())
    per_question = []

    for num, correct in sorted(correct_map.items()):
        q_type = correct.get("type", "choice")
        max_s = correct.get("score", 0)
        correct_ans = correct["answer"].strip()

        student_ans = ""
        if num in student_map:
            student_ans = student_map[num]["answer"].strip()

        if q_type == "choice":
            is_correct = student_ans.upper() == correct_ans.upper()
            score = max_s if is_correct else 0
        elif q_type == "fill":
            is_correct, score = _score_fill(student_ans, correct_ans, max_s)
        else:  # essay
            is_correct, score = _score_essay(student_ans, correct_ans, max_s)

        total_score += score
        per_question.append({
            "number": num,
            "student_answer": student_ans,
            "correct_answer": correct_ans,
            "is_correct": is_correct,
            "score": score,
            "max_score": max_s,
        })

    # Handle student answers without matching correct answers (extra answers)
    for num in sorted(set(student_map.keys()) - set(correct_map.keys())):
        per_question.append({
            "number": num,
            "student_answer": student_map[num]["answer"],
            "correct_answer": "",
            "is_correct": False,
            "score": 0,
            "max_score": 0,
        })

    return {"total_score": total_score, "max_score": max_score, "per_question": per_question}


def _score_fill(student_ans: str, correct_ans: str, max_score: float) -> tuple:
    """Score fill-in-the-blank: exact match or keyword overlap."""
    if student_ans == correct_ans:
        return True, max_score

    correct_keywords = set(correct_ans.split())
    student_keywords = set(student_ans.split())
    if correct_keywords:
        overlap = len(correct_keywords & student_keywords) / len(correct_keywords)
        if overlap >= 0.8:
            return True, max_score * overlap
    return False, 0


def _score_essay(student_ans: str, correct_ans: str, max_score: float) -> tuple:
    """Score essay/short-answer: fuzzy string similarity."""
    if not student_ans:
        return False, 0
    ratio = difflib.SequenceMatcher(None, student_ans, correct_ans).ratio()
    if ratio > 0.85:
        return True, max_score
    if ratio > 0.5:
        score = round(max_score * ratio, 1)
        return ratio > 0.7, score
    return False, 0
