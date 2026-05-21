import json
import logging
import time
from typing import Optional

import requests

from app.config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL

logger = logging.getLogger(__name__)


def _call_deepseek(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.3,
    max_tokens: int = 4096,
    timeout: int = 120,
    retries: int = 2,
) -> Optional[str]:
    """Unified DeepSeek API call with retry logic."""
    if not DEEPSEEK_API_KEY:
        logger.warning("DEEPSEEK_API_KEY not set")
        return None

    prompt_len = len(system_prompt) + len(user_prompt)
    logger.info("DeepSeek call: model=%s temp=%.2f max_tokens=%d prompt_len=%d",
                DEEPSEEK_MODEL, temperature, max_tokens, prompt_len)

    for attempt in range(retries + 1):
        try:
            t0 = time.time()
            resp = requests.post(
                f"{DEEPSEEK_BASE_URL}/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": DEEPSEEK_MODEL,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
                timeout=timeout,
            )
            resp.raise_for_status()
            data = resp.json()
            choices = data.get("choices", [])
            if not choices:
                raise ValueError(f"DeepSeek returned empty choices: {data}")
            content = choices[0].get("message", {}).get("content")
            if content is None:
                raise ValueError(f"DeepSeek response missing content: {choices[0]}")
            usage = data.get("usage", {})
            logger.info(
                "DeepSeek OK: duration=%.2fs prompt_tokens=%s completion_tokens=%s result_len=%d preview=%s",
                time.time() - t0,
                usage.get("prompt_tokens", "?"),
                usage.get("completion_tokens", "?"),
                len(content),
                content[:200].replace("\n", " "),
            )
            return content
        except Exception as e:
            logger.error("DeepSeek API error (attempt %d/%d): %s", attempt + 1, retries + 1, e)
            if attempt < retries:
                time.sleep(2 ** attempt)
    return None


def extract_json_from_response(content: str) -> Optional[dict | list]:
    """Extract JSON from AI response, handling markdown code fences."""
    if not content:
        return None
    content = content.strip()
    if content.startswith("```"):
        lines = content.split("\n")
        end = -1 if lines[-1].strip() == "```" else len(lines)
        content = "\n".join(lines[1:end])
        if content.startswith("json"):
            content = content[4:].strip()
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        logger.error("Failed to parse JSON from response: %s", content[:200])
        return None


def ask_json(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.1,
    max_tokens: int = 8192,
) -> Optional[dict | list]:
    """Call DeepSeek and parse response as JSON."""
    content = _call_deepseek(system_prompt, user_prompt, temperature, max_tokens)
    return extract_json_from_response(content)


def ask_text(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.7,
    max_tokens: int = 4096,
) -> Optional[str]:
    """Call DeepSeek and return raw text response."""
    return _call_deepseek(system_prompt, user_prompt, temperature, max_tokens)
