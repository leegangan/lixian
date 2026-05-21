import statistics
from collections import defaultdict
from typing import Dict, List

from app.models.database import KnowledgePoint, Exam, Question, Submission, SubmissionAnswer, get_session
from app.services.parser_service import generate_exam_analysis, analyze_student_progress


def exam_analysis(exam_id: int) -> dict:
    """Generate comprehensive analysis for an exam."""
    from sqlalchemy import select
    from sqlalchemy.orm import joinedload

    with get_session() as session:
        exam = session.get(Exam, exam_id)
        if not exam:
            return {"error": "Exam not found"}

        subs = session.execute(
            select(Submission)
            .where(Submission.exam_id == exam_id)
            .options(
                joinedload(Submission.answers)
                .joinedload(SubmissionAnswer.question)
            )
        ).unique().scalars().all()

        if not subs:
            return {"exam_id": exam_id, "exam_name": exam.name, "error": "No submissions"}

        questions = session.execute(
            select(Question).where(Question.exam_id == exam_id).order_by(Question.number)
        ).scalars().all()

        question_map = {q.id: q for q in questions}

        records = []
        for sub in subs:
            records.append({
                "submission_id": sub.id,
                "student_name": sub.student_name,
                "total_score": sub.total_score,
                "max_score": sub.max_score,
                "answers": [
                    {
                        "question_id": a.question_id,
                        "number": question_map[a.question_id].number if a.question_id in question_map else 0,
                        "is_correct": a.is_correct,
                        "score": a.score,
                        "max_score": a.max_score,
                    }
                    for a in sub.answers
                ],
            })

    scores = [r["total_score"] for r in records]
    max_scores = [r["max_score"] for r in records]
    count = len(scores)
    avg_max = statistics.mean(max_scores) if max_scores else 0

    summary = {
        "student_count": count,
        "mean": round(statistics.mean(scores), 2) if scores else 0,
        "median": round(statistics.median(scores), 2) if scores else 0,
        "stdev": round(statistics.stdev(scores), 2) if count > 1 else 0,
        "max_score": round(max(scores), 2) if scores else 0,
        "min_score": round(min(scores), 2) if scores else 0,
        "avg_max_score": round(avg_max, 2),
        "pass_rate": round(_pass_rate(scores, avg_max), 2),
    }

    distribution = _score_distribution(scores, avg_max)

    # Per-question stats
    q_data = defaultdict(lambda: {"correct": 0, "total": 0, "scores": [], "max_score": 0})
    for r in records:
        for a in r["answers"]:
            num = a["number"]
            q_data[num]["correct"] += 1 if a["is_correct"] else 0
            q_data[num]["total"] += 1
            q_data[num]["scores"].append(a["score"])
            q_data[num]["max_score"] = a["max_score"]

    question_stats = []
    for num in sorted(q_data):
        d = q_data[num]
        question_stats.append({
            "number": num,
            "correct_rate": round(d["correct"] / d["total"], 3) if d["total"] else 0,
            "avg_score": round(statistics.mean(d["scores"]), 2) if d["scores"] else 0,
            "max_score": d["max_score"],
        })

    # Ranking
    ranking = sorted(
        [{"student_name": r["student_name"], "total_score": r["total_score"], "max_score": r["max_score"]} for r in records],
        key=lambda x: x["total_score"],
        reverse=True,
    )
    for i, r in enumerate(ranking):
        r["rank"] = i + 1

    # AI analysis
    ai_analysis = generate_exam_analysis(exam.name, summary, question_stats)

    return {
        "exam_id": exam_id,
        "exam_name": exam.name,
        "summary": summary,
        "distribution": distribution,
        "question_stats": question_stats,
        "ranking": ranking,
        "ai_analysis": ai_analysis or "",
    }


def student_progress(student_name: str) -> dict:
    """Get multi-exam progress analysis for a student."""
    from sqlalchemy import select
    from sqlalchemy.orm import joinedload

    with get_session() as session:
        subs = session.execute(
            select(Submission)
            .where(Submission.student_name == student_name)
            .options(
                joinedload(Submission.exam),
                joinedload(Submission.answers)
                .joinedload(SubmissionAnswer.question)
                .joinedload(Question.knowledge_point),
            )
            .order_by(Submission.created_at.asc())
        ).unique().scalars().all()

    if not subs:
        return {"error": "未找到该学生的成绩记录"}

    exams = []
    knowledge_stats = {}

    for sub in subs:
        exam = sub.exam
        exam_name = exam.name if exam else ""

        per_question = []
        for a in sub.answers:
            q = a.question
            kp_name = q.knowledge_point.name if q and q.knowledge_point else ""
            if not kp_name:
                kp_name = "未分类"

            per_question.append({
                "number": q.number if q else 0,
                "type": q.type if q else "",
                "student_answer": a.student_answer,
                "correct_answer": a.correct_answer,
                "is_correct": a.is_correct,
                "score": a.score,
                "max_score": a.max_score,
                "knowledge_point": kp_name,
            })

            # Aggregate knowledge stats
            if kp_name not in knowledge_stats:
                knowledge_stats[kp_name] = {}
            if exam_name not in knowledge_stats[kp_name]:
                knowledge_stats[kp_name][exam_name] = {"correct": 0, "total": 0, "score": 0, "max": 0}
            knowledge_stats[kp_name][exam_name]["total"] += 1
            knowledge_stats[kp_name][exam_name]["max"] += a.max_score
            if a.is_correct:
                knowledge_stats[kp_name][exam_name]["correct"] += 1
                knowledge_stats[kp_name][exam_name]["score"] += a.score

        exams.append({
            "exam_name": exam_name,
            "date": sub.created_at.isoformat() if sub.created_at else "",
            "total_score": sub.total_score,
            "max_score": sub.max_score,
            "per_question": per_question,
        })

    # Summarize knowledge stats
    knowledge_summary = {}
    for kp, exam_data in knowledge_stats.items():
        knowledge_summary[kp] = {}
        for ename, d in exam_data.items():
            rate = round(d["correct"] / d["total"] * 100, 1) if d["total"] else 0
            knowledge_summary[kp][ename] = f"{d['correct']}/{d['total']} ({rate}%, {d['score']}/{d['max']})"

    ai_analysis = analyze_student_progress(student_name, exams, knowledge_summary)

    return {
        "student_name": student_name,
        "exams": exams,
        "knowledge_stats": knowledge_summary,
        "ai_analysis": ai_analysis or "",
    }


def _score_distribution(scores: List[float], max_score: float) -> List[dict]:
    if max_score <= 0:
        return []
    ranges = [
        ("excellent", 0.9, "90%+"),
        ("good", 0.8, "80-89%"),
        ("average", 0.7, "70-79%"),
        ("below_average", 0.6, "60-69%"),
        ("poor", 0.0, "<60%"),
    ]
    result = []
    total = len(scores)
    for label, lo, desc in ranges:
        lo_val = round(max_score * lo, 1)
        hi = max_score * (lo + 0.1) if label != "poor" else max_score * 0.6
        hi_val = round(max_score * (lo + 0.1), 1) if label != "poor" else round(max_score * 0.6, 1)
        count = sum(1 for s in scores if lo_val <= s < hi_val) if label != "excellent" else sum(1 for s in scores if s >= lo_val)
        if label == "poor":
            count = sum(1 for s in scores if s < lo_val)
        result.append({
            "label": label,
            "range": desc,
            "count": count,
            "percentage": round(count / total * 100, 1) if total else 0,
        })
    return result


def _pass_rate(scores: List[float], max_score: float) -> float:
    if max_score <= 0 or not scores:
        return 0
    threshold = max_score * 0.6
    return sum(1 for s in scores if s >= threshold) / len(scores)
