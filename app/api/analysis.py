from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.services.analysis_service import exam_analysis, student_progress

router = APIRouter()


@router.get("/exam/{exam_id}")
def get_exam_analysis(exam_id: int):
    result = exam_analysis(exam_id)
    if "error" in result and result["error"] != "No submissions":
        raise HTTPException(404, result["error"])
    return result


@router.get("/student")
def get_student_progress(student_name: str = Query(...)):
    result = student_progress(student_name)
    if "error" in result:
        raise HTTPException(404, result["error"])
    return result
