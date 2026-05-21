from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


# ── Knowledge Point ──
class KnowledgePointCreate(BaseModel):
    name: str
    category: str = ""
    description: str = ""


class KnowledgePointUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None


class KnowledgePointResponse(BaseModel):
    id: int
    name: str
    category: str
    description: str
    created_at: datetime
    model_config = {"from_attributes": True}


# ── Question ──
class QuestionConfig(BaseModel):
    number: int
    type: str = "choice"  # choice | fill | essay
    content: str = ""
    score: float = 0
    correct_answer: str = ""
    knowledge_point_id: Optional[int] = None


class QuestionResponse(BaseModel):
    id: int
    exam_id: int
    number: int
    type: str
    content: str
    score: float
    correct_answer: str
    knowledge_point_id: Optional[int] = None
    knowledge_point_name: Optional[str] = None
    sort_order: int
    created_at: datetime
    model_config = {"from_attributes": True}


# ── Exam ──
class ExamCreate(BaseModel):
    name: str
    subject: str = "英语"
    grade_level: str = ""
    questions: List[QuestionConfig] = []


class ExamUpdate(BaseModel):
    name: Optional[str] = None
    subject: Optional[str] = None
    grade_level: Optional[str] = None
    questions: Optional[List[QuestionConfig]] = None


class ExamResponse(BaseModel):
    id: int
    name: str
    subject: str
    grade_level: str
    total_score: float
    question_count: int = 0
    submission_count: int = 0
    created_at: datetime
    model_config = {"from_attributes": True}


class ExamDetailResponse(ExamResponse):
    questions: List[QuestionResponse] = []


# ── Submission ──
class SubmissionAnswerResponse(BaseModel):
    id: int
    question_id: int
    question_number: int
    question_type: str
    student_answer: str
    correct_answer: str
    is_correct: bool
    score: float
    max_score: float
    ai_comment: str
    knowledge_point_name: Optional[str] = None
    model_config = {"from_attributes": True}


class SubmissionResponse(BaseModel):
    id: int
    exam_id: int
    exam_name: str
    student_name: str
    total_score: float
    max_score: float
    ai_analysis: str
    status: str
    answers: List[SubmissionAnswerResponse] = []
    created_at: datetime
    model_config = {"from_attributes": True}


class SubmissionListResponse(BaseModel):
    submissions: List[SubmissionResponse]
    count: int


# ── Analysis ──
class ExamAnalysisResponse(BaseModel):
    exam_id: int
    exam_name: str
    summary: dict
    distribution: List[dict]
    question_stats: List[dict]
    ranking: List[dict]
    ai_analysis: str = ""


class StudentProgressResponse(BaseModel):
    student_name: str
    exams: List[dict]
    ai_analysis: str = ""


# ── Prompt ──
class PromptCreate(BaseModel):
    name: str
    description: str = ""
    system_prompt: str = ""
    user_prompt_template: str = ""


class PromptUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    system_prompt: Optional[str] = None
    user_prompt_template: Optional[str] = None


class PromptResponse(BaseModel):
    id: int
    name: str
    description: str
    system_prompt: str
    user_prompt_template: str
    created_at: datetime
    model_config = {"from_attributes": True}


# ── OCR / AI ──
class OCRPreviewResponse(BaseModel):
    questions: List[dict]
    exam_meta: Optional[dict] = None
    raw_text: str
    parsed_by: str


class AIRawRequest(BaseModel):
    ocr_text: str = ""
    instruction: str = ""
