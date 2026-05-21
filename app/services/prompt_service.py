import json
import logging
from typing import Optional

from sqlalchemy import select

from app.models.database import Prompt, get_session

logger = logging.getLogger(__name__)

# Built-in defaults
_DEFAULTS = {
    "parse_exam": {
        "system": "你是一个精准的试卷数据提取工具。只返回JSON，不附加任何其他文字。",
        "template": """这是一套英语试题的OCR解析结果，请分析并提取试题结构。

## OCR文本
{ocr_text}

## 要求
1. 遍历整个OCR文本，识别试卷结构：分几个部分、每个部分考什么
2. 列出所有题号，确定每题题型（choice选择题/fill填空题/essay简答题/写作）、分值
3. 不要提取答案，答案由单独的答案图片处理

## 输出格式
{{
  "exam_info": {{"name": "试卷名称", "total_score": 150}},
  "sections": [
    {{
      "name": "第一部分",
      "subsections": [
        {{
          "name": "第一节",
          "score_per_question": 1,
          "questions": [
            {{"number": 1, "type": "choice", "content": "题目内容"}}
          ]
        }}
      ]
    }}
  ]
}}

只返回JSON。""",
    },
    "parse_answer": {
        "system": "你是一个精准的答案提取工具。只返回JSON，不附加任何其他文字。",
        "template": """请从以下答案图片的OCR文本中提取标准答案。

## 答案OCR文本
{ocr_text}

## 已有题目列表
{questions_summary}

## 要求
- 将答案匹配到对应题号
- 选择题答案只能是A/B/C/D
- OCR常把B错认成E，请修正

## 输出格式
[{{"number": 1, "answer": "A"}}, {{"number": 2, "answer": "B"}}]

只返回JSON数组。""",
    },
    "grade_submission": {
        "system": "你是一位专业、严谨的英语教师，负责批改学生试卷。",
        "template": """请批改以下学生答卷，给出逐题评分和总体评语。

## 考试名称
{exam_name}

## 题目和标准答案
{questions_json}

## 学生答卷OCR文本
{ocr_text}

## 要求
对于每道题：
- 选择题：与标准答案比对，正确得满分，错误得0分
- 填空题：答案匹配，关键词部分匹配酌情给分
- 简答题/作文：从内容完整性、语法、词汇方面评判

## 输出格式（JSON）
{{
  "total_score": 85.5,
  "max_score": 150,
  "answers": [
    {{
      "number": 1,
      "student_answer": "B",
      "correct_answer": "B",
      "is_correct": true,
      "score": 1,
      "max_score": 1,
      "comment": ""
    }}
  ],
  "analysis": "总体评语（Markdown格式，简洁专业，适合给家长看）"
}}

只返回JSON。""",
    },
    "exam_analysis": {
        "system": "你是一位资深教育分析师，擅长基于数据给出精准的学业评价。",
        "template": """请分析以下考试数据并生成综合报告。

## 考试名称
{exam_name}

## 统计数据
{stats_json}

## 逐题分析
{question_stats_json}

## 要求
1. 总体评价（1-2句话概括考试情况）
2. 薄弱环节分析（哪些知识点/题型需要加强）
3. 教学建议（2-3条针对性建议）

请用 Markdown 格式输出，语言专业、简洁。""",
    },
    "student_progress": {
        "system": "你是一位资深教育分析师。",
        "template": """请分析以下学生在多次考试中的表现。

## 学生姓名
{student_name}

## 历次考试数据
{exams_json}

## 知识板块变化
{knowledge_stats_json}

## 要求
1. 总分趋势：成绩是上升、下降还是波动
2. 知识板块分析：稳定得分/持续薄弱/明显进步的板块
3. 个性化建议（3-5条具体建议）

Markdown格式输出。""",
    },
    "classify_knowledge": {
        "system": "你是一位资深英语教育专家，精通英语试题的知识点分类。只返回JSON，不附加任何其他文字。",
        "template": """请分析以下英语试题，为每道题推断其考察的知识点。

## 题目列表
{questions_json}

## 要求
1. 根据题目内容（题干、选项），推断每道题考察的知识点
2. 知识点命名规则：大类别-具体考点，例如 "听力理解-细节捕捉"、"阅读理解-主旨归纳"、"语法-定语从句"、"词汇-近义词辨析"、"写作-观点表达"
3. 每道题给出 category（大类别），如"听力"、"阅读"、"语法"、"词汇"、"完形填空"、"写作"、"翻译"
4. 如果题型是 choice 但没有明确的题干内容，从选项中推断

## 输出格式
[
  {{"number": 1, "knowledge_point": "听力理解-细节捕捉", "category": "听力"}},
  {{"number": 2, "knowledge_point": "听力理解-地点推断", "category": "听力"}}
]

只返回JSON数组。""",
    },
}


def get_prompt(name: str, **kwargs) -> Optional[dict]:
    """Get a prompt by name, format the user template with kwargs.

    Returns dict with 'system' and 'user' keys, or None if not found.
    """
    with get_session() as session:
        row = session.execute(select(Prompt).where(Prompt.name == name)).scalar_one_or_none()
        if row:
            system = row.system_prompt
            template = row.user_prompt_template
        else:
            default = _DEFAULTS.get(name, {})
            system = default.get("system", "")
            template = default.get("template", "")

    if not template:
        return None

    try:
        user = template.format(**kwargs)
    except KeyError as e:
        logger.warning("Missing key in prompt template '%s': %s", name, e)
        user = template
        for k, v in kwargs.items():
            user = user.replace("{" + k + "}", str(v))

    return {"system": system, "user": user}


def save_prompt(name: str, description: str, system_prompt: str, user_prompt_template: str):
    """Create or update a prompt template."""
    with get_session() as session:
        row = session.execute(select(Prompt).where(Prompt.name == name)).scalar_one_or_none()
        if row:
            row.description = description
            row.system_prompt = system_prompt
            row.user_prompt_template = user_prompt_template
        else:
            session.add(Prompt(
                name=name,
                description=description,
                system_prompt=system_prompt,
                user_prompt_template=user_prompt_template,
            ))
        session.commit()


def list_prompts() -> list:
    """List all prompts (built-in defaults + custom overrides)."""
    with get_session() as session:
        custom_rows = session.execute(select(Prompt).order_by(Prompt.name)).scalars().all()
    custom_names = {r.name for r in custom_rows}
    custom_map = {r.name: r for r in custom_rows}

    result = []
    # Add built-in defaults first
    for name, cfg in _DEFAULTS.items():
        is_custom = name in custom_names
        result.append({
            "name": name,
            "description": custom_map[name].description if is_custom else "",
            "is_custom": is_custom,
            "created_at": custom_map[name].created_at.isoformat() if is_custom else None,
        })
    # Add any custom prompts not in defaults
    for r in custom_rows:
        if r.name not in _DEFAULTS:
            result.append({
                "name": r.name,
                "description": r.description,
                "is_custom": True,
                "created_at": r.created_at.isoformat(),
            })
    return result


def get_prompt_detail(name: str) -> Optional[dict]:
    """Get full prompt detail by name (custom overrides default)."""
    with get_session() as session:
        row = session.execute(select(Prompt).where(Prompt.name == name)).scalar_one_or_none()

    default = _DEFAULTS.get(name, {})
    if row:
        return {
            "name": row.name,
            "description": row.description,
            "system_prompt": row.system_prompt,
            "user_prompt_template": row.user_prompt_template,
            "is_custom": True,
            "created_at": row.created_at.isoformat(),
        }
    elif default:
        return {
            "name": name,
            "description": "",
            "system_prompt": default.get("system", ""),
            "user_prompt_template": default.get("template", ""),
            "is_custom": False,
            "created_at": None,
        }
    return None


def delete_prompt(name: str) -> bool:
    """Delete a custom prompt. Built-in defaults cannot be deleted."""
    if name in _DEFAULTS:
        # Reset to default by deleting the custom override
        with get_session() as session:
            row = session.execute(select(Prompt).where(Prompt.name == name)).scalar_one_or_none()
            if row:
                session.delete(row)
                session.commit()
                return True
            return False
    with get_session() as session:
        row = session.execute(select(Prompt).where(Prompt.name == name)).scalar_one_or_none()
        if not row:
            return False
        session.delete(row)
        session.commit()
        return True
