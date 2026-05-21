from typing import List

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.models.database import Exam, KnowledgePoint, Question, get_session
from app.models.schemas import (
    ExamCreate,
    ExamDetailResponse,
    ExamResponse,
    ExamUpdate,
    KnowledgePointCreate,
    KnowledgePointResponse,
    KnowledgePointUpdate,
    OCRPreviewResponse,
    QuestionConfig,
    QuestionResponse,
)
from app.services.knowledge_service import classify_questions
from app.services.ocr_service import ocr_pages
from app.services.parser_service import parse_exam, parse_answer_key
from app.utils.file_utils import save_upload

router = APIRouter()


# ═══════════════════════════════════════════
# Knowledge Points
# ═══════════════════════════════════════════

@router.get("/knowledge-points", response_model=List[KnowledgePointResponse])
def list_knowledge_points():
    with get_session() as session:
        from sqlalchemy import select
        rows = session.execute(
            select(KnowledgePoint).order_by(KnowledgePoint.name)
        ).scalars().all()
        return rows


@router.post("/knowledge-points", response_model=KnowledgePointResponse)
def create_knowledge_point(body: KnowledgePointCreate):
    with get_session() as session:
        kp = KnowledgePoint(**body.model_dump())
        session.add(kp)
        session.commit()
        session.refresh(kp)
        return kp


@router.put("/knowledge-points/{kp_id}", response_model=KnowledgePointResponse)
def update_knowledge_point(kp_id: int, body: KnowledgePointUpdate):
    with get_session() as session:
        kp = session.get(KnowledgePoint, kp_id)
        if not kp:
            raise HTTPException(404, "Knowledge point not found")
        for k, v in body.model_dump(exclude_unset=True).items():
            setattr(kp, k, v)
        session.commit()
        session.refresh(kp)
        return kp


@router.delete("/knowledge-points/{kp_id}")
def delete_knowledge_point(kp_id: int):
    with get_session() as session:
        kp = session.get(KnowledgePoint, kp_id)
        if not kp:
            raise HTTPException(404, "Knowledge point not found")
        session.delete(kp)
        session.commit()
        return {"ok": True}


# ═══════════════════════════════════════════
# OCR Preview (paper + answer key)
# ═══════════════════════════════════════════

@router.post("/preview", response_model=OCRPreviewResponse)
def preview_exam(
    paper_files: List[UploadFile] = File(...),
    key_files: List[UploadFile] = File(default=[]),
):
    """OCR exam paper + answer key, then use AI to parse structure and answers."""
    paper_paths = [save_upload(f) for f in paper_files]
    _, paper_text = ocr_pages(paper_paths)

    key_text = ""
    if key_files:
        key_paths = [save_upload(f) for f in key_files]
        _, key_text = ocr_pages(key_paths, page_offset=len(paper_paths))

    # Step 1: Parse exam structure from paper
    result = parse_exam(paper_text)
    questions = []
    exam_meta = None
    parsed_by = "ai"

    if result and isinstance(result, dict):
        exam_meta = {"exam_info": result.get("exam_info", {}), "sections": result.get("sections", [])}

        # Step 2: Build question list from parsed sections
        all_q = []
        for section in result.get("sections", []):
            for sub in section.get("subsections", []):
                spq = sub.get("score_per_question", 0)
                for q in sub.get("questions", []):
                    num = q.get("number", 0)
                    qtype = q.get("type", "choice")
                    if isinstance(qtype, str):
                        qtype = qtype.lower()
                    if qtype not in ("choice", "fill"):
                        qtype = "essay" if qtype in ("essay", "写作", "writing") else "choice"
                    all_q.append({
                        "number": num,
                        "type": qtype,
                        "score": spq,
                        "content": q.get("content", ""),
                        "knowledge_point_id": None,
                        "knowledge": "",
                        "category": "",
                    })

        # Step 3: AI auto-classify knowledge points
        classified = classify_questions(all_q)
        for i, c in enumerate(classified):
            if i < len(all_q):
                all_q[i]["knowledge_point_id"] = c.get("knowledge_point_id")
                all_q[i]["knowledge"] = c.get("knowledge_point", "")
                all_q[i]["category"] = c.get("category", "")

        # Step 4: Parse answer key WITH question context (only if key_files uploaded)
        answer_map = {}
        if key_text:
            import json as _json
            questions_summary = _json.dumps(all_q, ensure_ascii=False, indent=2)
            key_result = parse_answer_key(key_text, questions_summary)
            if key_result:
                answer_map = {a["number"]: a.get("answer", "") for a in key_result if "number" in a}

        # Step 5: Merge answers into questions
        for q in all_q:
            answer = answer_map.get(q["number"], "")
            if q["type"] == "choice" and answer and len(str(answer)) == 1:
                fix_map = {"E": "B", "e": "B", "F": "D", "f": "D"}
                answer = fix_map.get(str(answer).upper(), str(answer).upper())
            questions.append({**q, "answer": answer})
    else:
        parsed_by = "none"
        questions = []

    return OCRPreviewResponse(
        questions=questions,
        exam_meta=exam_meta,
        raw_text=paper_text + ("\n\n=== 答案区 ===\n" + key_text if key_text else ""),
        parsed_by=parsed_by,
    )


@router.post("/preview/answers")
def preview_answers(
    key_files: List[UploadFile] = File(...),
    questions: str = Form(...),
):
    """Step 2 only: upload answer key images to match answers against known questions."""
    import json as _json
    key_paths = [save_upload(f) for f in key_files]
    _, key_text = ocr_pages(key_paths)

    question_configs = _json.loads(questions)
    questions_summary = _json.dumps(question_configs, ensure_ascii=False, indent=2)
    key_result = parse_answer_key(key_text, questions_summary)

    answer_map = {}
    if key_result:
        answer_map = {a["number"]: a.get("answer", "") for a in key_result if "number" in a}

    result = []
    for q in question_configs:
        num = q.get("number", 0)
        answer = answer_map.get(num, "")
        if q.get("type") == "choice" and answer and len(str(answer)) == 1:
            fix_map = {"E": "B", "e": "B", "F": "D", "f": "D"}
            answer = fix_map.get(str(answer).upper(), str(answer).upper())
        result.append({**q, "answer": answer})

    return {"questions": result}


def _resolve_knowledge_point(knowledge_name: str) -> int | None:
    """Resolve a knowledge point name string to its ID, creating if needed."""
    if not knowledge_name or not knowledge_name.strip():
        return None
    name = knowledge_name.strip()
    from sqlalchemy import select
    with get_session() as session:
        kp = session.execute(
            select(KnowledgePoint).where(KnowledgePoint.name == name)
        ).scalar_one_or_none()
        if kp:
            return kp.id
        kp = KnowledgePoint(name=name)
        session.add(kp)
        session.commit()
        session.refresh(kp)
        return kp.id


# ═══════════════════════════════════════════
# Exams
# ═══════════════════════════════════════════

@router.get("/", response_model=List[ExamResponse])
def list_exams():
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload
    with get_session() as session:
        rows = session.execute(
            select(Exam)
            .options(
                selectinload(Exam.questions),
                selectinload(Exam.submissions),
            )
            .order_by(Exam.created_at.desc())
        ).unique().scalars().all()
        return [
            ExamResponse(
                id=e.id,
                name=e.name,
                subject=e.subject,
                grade_level=e.grade_level,
                total_score=e.total_score,
                question_count=len(e.questions),
                submission_count=len(e.submissions),
                created_at=e.created_at,
            )
            for e in rows
        ]


@router.post("/", response_model=ExamDetailResponse)
def create_exam(
    name: str = Form(...),
    subject: str = Form("英语"),
    grade_level: str = Form(""),
    questions: str = Form("[]"),
    paper_files: List[UploadFile] = File(default=[]),
    answer_files: List[UploadFile] = File(default=[]),
):
    import json
    question_configs = json.loads(questions)

    paper_path = ""
    answer_path = ""
    if paper_files:
        paper_path = save_upload(paper_files[0])
    if answer_files:
        answer_path = save_upload(answer_files[0])

    total_score = sum(q.get("score", 0) for q in question_configs)

    with get_session() as session:
        exam = Exam(
            name=name,
            subject=subject,
            grade_level=grade_level,
            total_score=total_score,
            paper_image_path=paper_path,
            answer_image_path=answer_path,
        )
        session.add(exam)
        session.flush()

        for i, qc in enumerate(question_configs):
            kp_id = qc.get("knowledge_point_id") or _resolve_knowledge_point(qc.get("knowledge", ""))
            session.add(Question(
                exam_id=exam.id,
                number=qc.get("number", i + 1),
                type=qc.get("type", "choice"),
                content=qc.get("content", ""),
                score=qc.get("score", 0),
                correct_answer=qc.get("answer", ""),
                knowledge_point_id=kp_id,
                sort_order=i,
            ))

        session.commit()
        session.refresh(exam)

    return _exam_detail(exam.id)


@router.get("/{exam_id}", response_model=ExamDetailResponse)
def get_exam(exam_id: int):
    return _exam_detail(exam_id)


@router.put("/{exam_id}", response_model=ExamDetailResponse)
def update_exam(
    exam_id: int,
    name: str = Form(...),
    subject: str = Form("英语"),
    grade_level: str = Form(""),
    questions: str = Form("[]"),
):
    import json
    question_configs = json.loads(questions)

    with get_session() as session:
        exam = session.get(Exam, exam_id)
        if not exam:
            raise HTTPException(404, "Exam not found")

        exam.name = name
        exam.subject = subject
        exam.grade_level = grade_level
        exam.total_score = sum(q.get("score", 0) for q in question_configs)

        # Replace questions
        from sqlalchemy import delete as sql_delete
        session.execute(sql_delete(Question).where(Question.exam_id == exam_id))
        for i, qc in enumerate(question_configs):
            kp_id = qc.get("knowledge_point_id") or _resolve_knowledge_point(qc.get("knowledge", ""))
            session.add(Question(
                exam_id=exam.id,
                number=qc.get("number", i + 1),
                type=qc.get("type", "choice"),
                content=qc.get("content", ""),
                score=qc.get("score", 0),
                correct_answer=qc.get("answer", ""),
                knowledge_point_id=kp_id,
                sort_order=i,
            ))

        session.commit()
        session.refresh(exam)

    return _exam_detail(exam_id)


@router.delete("/{exam_id}")
def delete_exam(exam_id: int):
    with get_session() as session:
        exam = session.get(Exam, exam_id)
        if not exam:
            raise HTTPException(404, "Exam not found")
        session.delete(exam)
        session.commit()
        return {"ok": True}


def _exam_detail(exam_id: int) -> ExamDetailResponse:
    from sqlalchemy import select, func
    from sqlalchemy.orm import joinedload
    with get_session() as session:
        exam = session.get(Exam, exam_id)
        if not exam:
            raise HTTPException(404, "Exam not found")

        qs = session.execute(
            select(Question)
            .where(Question.exam_id == exam_id)
            .options(joinedload(Question.knowledge_point))
            .order_by(Question.sort_order)
        ).unique().scalars().all()

        from app.models.database import Submission
        s_count = session.execute(
            select(func.count()).select_from(Submission).where(Submission.exam_id == exam_id)
        ).scalar() or 0

        questions = []
        for q in qs:
            kp_name = q.knowledge_point.name if q.knowledge_point else None
            questions.append(QuestionResponse(
                id=q.id,
                exam_id=q.exam_id,
                number=q.number,
                type=q.type,
                content=q.content,
                score=q.score,
                correct_answer=q.correct_answer,
                knowledge_point_id=q.knowledge_point_id,
                knowledge_point_name=kp_name,
                sort_order=q.sort_order,
                created_at=q.created_at,
            ))

        return ExamDetailResponse(
            id=exam.id,
            name=exam.name,
            subject=exam.subject,
            grade_level=exam.grade_level,
            total_score=exam.total_score,
            question_count=len(questions),
            submission_count=s_count,
            created_at=exam.created_at,
            questions=questions,
        )
