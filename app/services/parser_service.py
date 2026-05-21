import json
import logging
from typing import List, Optional

from app.services.deepseek_service import ask_json, ask_text
from app.services.prompt_service import get_prompt

logger = logging.getLogger(__name__)


def parse_exam(ocr_text: str) -> Optional[dict]:
    """Parse OCR'd exam paper text into structured sections and questions."""
    logger.info("parse_exam: ocr_text_len=%d", len(ocr_text))
    prompt = get_prompt("parse_exam", ocr_text=ocr_text[:12000])
    if not prompt:
        logger.warning("parse_exam: prompt not found")
        return None
    result = ask_json(prompt["system"], prompt["user"], temperature=0.1, max_tokens=8192)
    if result:
        sections = result.get("sections", []) if isinstance(result, dict) else []
        answer_key = result.get("answer_key", []) if isinstance(result, dict) else []
        all_nums = []
        for section in sections:
            for sub in section.get("subsections", []):
                for q in sub.get("questions", []):
                    all_nums.append(q.get("number", 0))
        logger.info("parse_exam OK: %d sections, question_numbers=%s, ocr_preview=%s",
                    len(sections), sorted(all_nums), ocr_text[:150].replace("\n", " "))
    else:
        logger.warning("parse_exam: AI returned no result, ocr_preview=%s",
                       ocr_text[:100].replace("\n", " "))
    return result


def parse_answer_key(ocr_text: str, questions_summary: str) -> Optional[list]:
    """Parse OCR'd answer key text, match answers to known questions."""
    logger.info("parse_answer_key: ocr_text_len=%d", len(ocr_text))
    prompt = get_prompt("parse_answer", ocr_text=ocr_text[:8000], questions_summary=questions_summary)
    if not prompt:
        logger.warning("parse_answer_key: prompt not found")
        return None
    result = ask_json(prompt["system"], prompt["user"], temperature=0.1, max_tokens=4096)
    if result and isinstance(result, list):
        logger.info("parse_answer_key OK: %d answers", len(result))
    else:
        logger.warning("parse_answer_key: AI returned no result")
    return result


def grade_submission(
    exam_name: str,
    questions: list,
    ocr_text: str,
) -> Optional[dict]:
    """Grade a student submission via DeepSeek.

    Returns: {"total_score": float, "max_score": float, "answers": [...], "analysis": str}
    """
    logger.info("grade_submission: exam=%s questions=%d ocr_text_len=%d",
                exam_name, len(questions), len(ocr_text))
    questions_json = json.dumps(questions, ensure_ascii=False, indent=2)
    prompt = get_prompt(
        "grade_submission",
        exam_name=exam_name,
        questions_json=questions_json,
        ocr_text=ocr_text[:8000],
    )
    if not prompt:
        logger.warning("grade_submission: prompt not found")
        return None
    result = ask_json(prompt["system"], prompt["user"], temperature=0.2, max_tokens=8192)
    if result:
        logger.info("grade_submission OK: total=%.1f/%s", result.get("total_score", 0), result.get("max_score", "?"))
    else:
        logger.warning("grade_submission: AI returned no result")
    return result


def generate_exam_analysis(exam_name: str, stats: dict, question_stats: list) -> Optional[str]:
    """Generate AI analysis text for an exam."""
    prompt = get_prompt(
        "exam_analysis",
        exam_name=exam_name,
        stats_json=json.dumps(stats, ensure_ascii=False, indent=2),
        question_stats_json=json.dumps(question_stats, ensure_ascii=False, indent=2),
    )
    if not prompt:
        return None
    return ask_text(prompt["system"], prompt["user"], temperature=0.7, max_tokens=2048)


def analyze_student_progress(
    student_name: str, exams: list, knowledge_stats: dict
) -> Optional[str]:
    """Generate AI analysis for a student's progress across multiple exams."""
    prompt = get_prompt(
        "student_progress",
        student_name=student_name,
        exams_json=json.dumps(exams, ensure_ascii=False, indent=2),
        knowledge_stats_json=json.dumps(knowledge_stats, ensure_ascii=False, indent=2),
    )
    if not prompt:
        return None
    return ask_text(prompt["system"], prompt["user"], temperature=0.7, max_tokens=2048)


def debug_raw(ocr_text: str, instruction: str = "") -> str:
    """Send raw OCR text to DeepSeek for debugging."""
    if not instruction:
        return ocr_text[:8000]
    from app.services.deepseek_service import _call_deepseek
    result = _call_deepseek(
        system_prompt="你是一个数据提取工具。",
        user_prompt=instruction[:8000] if ocr_text.strip() == instruction.strip() else f"{instruction}\n\nOCR文本:\n{ocr_text[:8000]}",
        temperature=0.3,
        max_tokens=4096,
    )
    return result or "Error: API call failed"
