import base64
import hashlib
import json
import logging
import os
import tempfile
from io import BytesIO
from typing import List

import requests
from PIL import Image

from app.config import OCR_API_URL, OCR_APPCODE

logger = logging.getLogger(__name__)

_SUPPORTED_EXTS = {".jpg", ".jpeg", ".png", ".bmp"}


def _md5_file(path: str) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def recognize(image_path: str) -> List[dict]:
    """Call cloud OCR API with MD5-based caching."""
    md5 = _md5_file(image_path)

    from app.models.database import OCRCache, get_session

    with get_session() as session:
        from sqlalchemy import select
        cached = session.execute(select(OCRCache).where(OCRCache.md5 == md5)).scalar_one_or_none()
        if cached:
            logger.info("OCR cache hit: %s", md5)
            return json.loads(cached.blocks_json)

        blocks = _call_api(image_path)

        session.add(OCRCache(
            md5=md5,
            image_path=image_path,
            blocks_json=json.dumps(blocks, ensure_ascii=False),
        ))
        session.commit()
        logger.info("OCR cached: %s (%d blocks)", md5, len(blocks))
        return blocks


def _call_api(image_path: str) -> List[dict]:
    if not OCR_APPCODE:
        raise RuntimeError("OCR_APPCODE not configured")

    import time
    img_b64 = _encode_image(image_path)
    logger.info("OCR API call: image=%s size=%d", os.path.basename(image_path), len(img_b64))
    t0 = time.time()
    resp = requests.post(
        OCR_API_URL,
        json={"img": img_b64, "prob": True, "oricoord": True},
        headers={"Authorization": f"APPCODE {OCR_APPCODE}"},
        timeout=60,
    )
    resp.raise_for_status()
    data = resp.json()
    duration = time.time() - t0

    blocks = []
    for item in data.get("prism_wordsInfo", []):
        text = item.get("word", "")
        confidence = item.get("prob", 0) / 100.0
        bbox = _to_quad(item.get("pos", []))
        if text.strip():
            blocks.append({"text": text.strip(), "confidence": confidence, "bbox": bbox})

    blocks.sort(key=lambda b: (b["bbox"][0][1], b["bbox"][0][0]))
    logger.info("OCR API OK: duration=%.2fs blocks=%d first_words=%s",
                duration, len(blocks),
                [b["text"][:20] for b in blocks[:10]] if blocks else [])
    return blocks


def recognize_text(image_path: str) -> str:
    blocks = recognize(image_path)
    return "\n".join(b["text"] for b in blocks)


def ocr_pages(paths: List[str], page_offset: int = 0) -> tuple:
    """OCR multiple images, return combined blocks and raw text with page markers."""
    all_blocks = []
    all_raw = []
    temp_files = []
    try:
        for i, path in enumerate(paths):
            processed = _preprocess(path)
            if processed != path:
                temp_files.append(processed)
            blocks = recognize(processed)
            page_label = f"--- 第{i + 1 + page_offset}页 ---"
            all_raw.append(page_label)
            all_raw.extend(b["text"] for b in blocks)
            for b in blocks:
                b["_page"] = i
            all_blocks.extend(blocks)
    finally:
        for f in temp_files:
            try:
                os.remove(f)
            except OSError:
                pass
    return all_blocks, "\n".join(all_raw)


def _preprocess(image_path: str) -> str:
    """Grayscale, denoise, binarize. Returns path to temp preprocessed image."""
    import cv2
    img = cv2.imread(image_path)
    if img is None:
        return image_path
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    denoised = cv2.fastNlMeansDenoising(gray, h=10)
    _, binary = cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    fd, out_path = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    cv2.imwrite(out_path, binary)
    return out_path


def _encode_image(image_path: str) -> str:
    ext = os.path.splitext(image_path)[1].lower()
    if ext in _SUPPORTED_EXTS:
        with open(image_path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
    img = Image.open(image_path).convert("RGB")
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def _to_quad(pos: list) -> list:
    if not pos or len(pos) != 4:
        return [[0, 0], [0, 0], [0, 0], [0, 0]]
    return [[p["x"], p["y"]] for p in pos]
