import json
import logging
from typing import List

from app.models.database import KnowledgePoint, get_session
from app.services.deepseek_service import ask_json
from app.services.prompt_service import get_prompt

logger = logging.getLogger(__name__)


def classify_questions(questions: List[dict]) -> List[dict]:
    """Use AI to classify each question into knowledge points.

    Input: [{"number": 1, "type": "choice", "content": "What is Bill's favorite subject?"}, ...]
    Output: [{"number": 1, "type": "choice", "content": "...",
              "knowledge_point": "听力理解-细节捕捉", "category": "听力", "knowledge_point_id": 1}, ...]
    """
    if not questions:
        return []

    questions_json = json.dumps(questions, ensure_ascii=False, indent=2)
    prompt = get_prompt("classify_knowledge", questions_json=questions_json)
    if not prompt:
        logger.warning("classify_knowledge prompt not found")
        return _fallback_classify(questions)

    result = ask_json(prompt["system"], prompt["user"], temperature=0.1, max_tokens=4096)
    if not result or not isinstance(result, list):
        logger.warning("AI classification returned no result, using fallback")
        return _fallback_classify(questions)

    # result: [{"number": 1, "knowledge_point": "xx", "category": "xx"}, ...]
    classified = []
    result_map = {r["number"]: r for r in result if "number" in r}

    for q in questions:
        num = q["number"]
        ai = result_map.get(num, {})
        kp_name = ai.get("knowledge_point", "") or ""
        category = ai.get("category", "") or ""

        kp_id = _upsert_knowledge_point(kp_name, category)
        classified.append({
            "number": num,
            "type": q.get("type", "choice"),
            "content": q.get("content", ""),
            "score": q.get("score", 0),
            "knowledge_point": kp_name,
            "category": category,
            "knowledge_point_id": kp_id,
        })

    logger.info("classify_questions: %d questions, %d with knowledge points",
                len(classified),
                len([c for c in classified if c["knowledge_point_id"]]))

    return classified


def _upsert_knowledge_point(name: str, category: str) -> int:
    """Find or create a KnowledgePoint, return its id."""
    if not name:
        return None
    with get_session() as session:
        from sqlalchemy import select
        kp = session.execute(
            select(KnowledgePoint).where(KnowledgePoint.name == name)
        ).scalar_one_or_none()
        if kp:
            if category and not kp.category:
                kp.category = category
                session.commit()
            return kp.id
        kp = KnowledgePoint(name=name, category=category)
        session.add(kp)
        session.commit()
        session.refresh(kp)
        return kp.id


def _fallback_classify(questions: List[dict]) -> List[dict]:
    """Return questions without knowledge points when AI fails."""
    return [
        {**q, "knowledge_point": "", "category": "", "knowledge_point_id": None}
        for q in questions
    ]
