import hashlib
import os
from datetime import date

from fastapi import UploadFile

from app.config import UPLOAD_DIR


def save_upload(file: UploadFile) -> str:
    """Save uploaded file with MD5-based name to avoid duplicates."""
    content = file.file.read()
    md5 = hashlib.md5(content).hexdigest()
    ext = os.path.splitext(file.filename or "img.jpg")[1] or ".jpg"
    folder = os.path.join(UPLOAD_DIR, date.today().isoformat())
    os.makedirs(folder, exist_ok=True)
    filepath = os.path.join(folder, f"{md5}{ext}")
    if not os.path.exists(filepath):
        with open(filepath, "wb") as f:
            f.write(content)
    return filepath
