from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text, create_engine, Boolean
from sqlalchemy.orm import DeclarativeBase, Session, relationship

from app.config import DB_PATH

engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)


class Base(DeclarativeBase):
    pass


class KnowledgePoint(Base):
    __tablename__ = "knowledge_points"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    category = Column(String(255), default="")
    description = Column(Text, default="")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    questions = relationship("Question", back_populates="knowledge_point")


class Exam(Base):
    __tablename__ = "exams"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    subject = Column(String(255), default="英语")
    grade_level = Column(String(255), default="")
    total_score = Column(Float, default=0)
    paper_image_path = Column(String(512), default="")
    answer_image_path = Column(String(512), default="")
    exam_meta_json = Column(Text, default="")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    questions = relationship("Question", back_populates="exam", cascade="all, delete-orphan")
    submissions = relationship("Submission", back_populates="exam")


class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    exam_id = Column(Integer, ForeignKey("exams.id"), nullable=False)
    number = Column(Integer, nullable=False)
    type = Column(String(50), nullable=False, default="choice")  # choice | fill | essay
    content = Column(Text, default="")
    score = Column(Float, default=0)
    correct_answer = Column(Text, default="")
    knowledge_point_id = Column(Integer, ForeignKey("knowledge_points.id"), nullable=True)
    sort_order = Column(Integer, default=0)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    exam = relationship("Exam", back_populates="questions")
    knowledge_point = relationship("KnowledgePoint", back_populates="questions")
    submission_answers = relationship("SubmissionAnswer", back_populates="question")


class Submission(Base):
    __tablename__ = "submissions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    exam_id = Column(Integer, ForeignKey("exams.id"), nullable=False)
    student_name = Column(String(255), default="")
    image_path = Column(String(512), default="")
    total_score = Column(Float, default=0)
    max_score = Column(Float, default=0)
    ai_analysis = Column(Text, default="")
    status = Column(String(50), default="pending")  # pending | graded | error
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    exam = relationship("Exam", back_populates="submissions")
    answers = relationship("SubmissionAnswer", back_populates="submission", cascade="all, delete-orphan")


class SubmissionAnswer(Base):
    __tablename__ = "submission_answers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    submission_id = Column(Integer, ForeignKey("submissions.id"), nullable=False)
    question_id = Column(Integer, ForeignKey("questions.id"), nullable=False)
    student_answer = Column(Text, default="")
    is_correct = Column(Boolean, default=False)
    score = Column(Float, default=0)
    max_score = Column(Float, default=0)
    ai_comment = Column(Text, default="")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    submission = relationship("Submission", back_populates="answers")
    question = relationship("Question", back_populates="submission_answers")


class Prompt(Base):
    __tablename__ = "prompts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), unique=True, nullable=False)
    description = Column(Text, default="")
    system_prompt = Column(Text, default="")
    user_prompt_template = Column(Text, default="")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


# Legacy tables preserved for OCR cache
class OCRCache(Base):
    __tablename__ = "ocr_cache"

    id = Column(Integer, primary_key=True, autoincrement=True)
    md5 = Column(String(32), unique=True, index=True)
    image_path = Column(String(512))
    blocks_json = Column(Text)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


def init_db():
    Base.metadata.create_all(engine)


def get_session() -> Session:
    return Session(engine)
