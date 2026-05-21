import json
from typing import List, Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.models.database import Exam, Question, Submission, SubmissionAnswer, get_session
from app.models.schemas import SubmissionAnswerResponse, SubmissionResponse
from app.services.ocr_service import ocr_pages
from app.services.parser_service import grade_submission
from app.utils.file_utils import save_upload

router = APIRouter()


@router.post("/", response_model=SubmissionResponse)
def submit_for_grading(
    files: List[UploadFile] = File(...),
    exam_id: int = Form(...),
    student_name: Optional[str] = Form(None),
):
    """Upload student exam paper images, grade via AI, save results."""
    from sqlalchemy import select

    with get_session() as session:
        exam = session.get(Exam, exam_id)
        if not exam:
            raise HTTPException(404, "Exam not found")

        questions = session.execute(
            select(Question).where(Question.exam_id == exam_id).order_by(Question.sort_order)
        ).scalars().all()

    if not questions:
        raise HTTPException(400, "Exam has no questions")

    # Save images and OCR
    paths = [save_upload(f) for f in files]
    _, ocr_text = ocr_pages(paths)

    # Build question list for AI grading
    question_list = [
        {
            "number": q.number,
            "type": q.type,
            "content": q.content,
            "score": q.score,
            "correct_answer": q.correct_answer,
        }
        for q in questions
    ]

    # Call DeepSeek for grading
    result = grade_submission(exam.name, question_list, ocr_text)

    if not result:
        raise HTTPException(500, "AI grading failed")

    total_score = result.get("total_score", 0)
    max_score = result.get("max_score", exam.total_score)
    ai_answers = result.get("answers", [])
    ai_analysis = result.get("analysis", "")

    # Build answer map by question number
    question_by_number = {q.number: q for q in questions}

    with get_session() as session:
        sub = Submission(
            exam_id=exam_id,
            student_name=student_name or "",
            image_path=paths[0],
            total_score=total_score,
            max_score=max_score,
            ai_analysis=ai_analysis,
            status="graded",
        )
        session.add(sub)
        session.flush()

        for ans in ai_answers:
            num = ans.get("number", 0)
            q = question_by_number.get(num)
            if q:
                session.add(SubmissionAnswer(
                    submission_id=sub.id,
                    question_id=q.id,
                    student_answer=str(ans.get("student_answer", "")),
                    is_correct=ans.get("is_correct", False),
                    score=ans.get("score", 0),
                    max_score=ans.get("max_score", q.score),
                    ai_comment=ans.get("comment", ""),
                ))

        session.commit()
        session.refresh(sub)

    return _submission_detail(sub.id)


@router.get("/{submission_id}", response_model=SubmissionResponse)
def get_submission(submission_id: int):
    return _submission_detail(submission_id)


@router.get("/")
def list_submissions(exam_id: Optional[int] = None):
    from sqlalchemy import select
    from sqlalchemy.orm import joinedload
    with get_session() as session:
        q = select(Submission).options(joinedload(Submission.exam))
        if exam_id:
            q = q.where(Submission.exam_id == exam_id)
        rows = session.execute(q.order_by(Submission.created_at.desc())).unique().scalars().all()

        return {
            "submissions": [
                {
                    "id": s.id,
                    "exam_name": s.exam.name if s.exam else "",
                    "student_name": s.student_name,
                    "total_score": s.total_score,
                    "max_score": s.max_score,
                    "status": s.status,
                    "created_at": s.created_at.isoformat(),
                }
                for s in rows
            ],
            "count": len(rows),
        }


def _submission_detail(submission_id: int) -> SubmissionResponse:
    from sqlalchemy import select
    from sqlalchemy.orm import joinedload
    with get_session() as session:
        sub = session.get(Submission, submission_id,
            options=[joinedload(Submission.exam)])
        if not sub:
            raise HTTPException(404, "Submission not found")

        answers = session.execute(
            select(SubmissionAnswer)
            .where(SubmissionAnswer.submission_id == sub.id)
            .options(joinedload(SubmissionAnswer.question).joinedload(Question.knowledge_point))
        ).unique().scalars().all()

        answer_responses = []
        for a in answers:
            q = a.question
            kp_name = q.knowledge_point.name if q and q.knowledge_point else None

            answer_responses.append(SubmissionAnswerResponse(
                id=a.id,
                question_id=a.question_id,
                question_number=q.number if q else 0,
                question_type=q.type if q else "",
                student_answer=a.student_answer,
                correct_answer=q.correct_answer if q else "",
                is_correct=a.is_correct,
                score=a.score,
                max_score=a.max_score,
                ai_comment=a.ai_comment,
                knowledge_point_name=kp_name,
            ))

        return SubmissionResponse(
            id=sub.id,
            exam_id=sub.exam_id,
            exam_name=sub.exam.name if sub.exam else "",
            student_name=sub.student_name,
            total_score=sub.total_score,
            max_score=sub.max_score,
            ai_analysis=sub.ai_analysis,
            status=sub.status,
            answers=answer_responses,
            created_at=sub.created_at,
        )
