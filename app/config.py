import os

from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
DB_PATH = os.path.join(BASE_DIR, "data.db")

load_dotenv(os.path.join(BASE_DIR, ".env"))

# OCR API
OCR_API_URL = os.getenv("OCR_API_URL", "https://gjbsb.market.alicloudapi.com/ocrservice/advanced")
OCR_APPCODE = os.getenv("OCR_APPCODE", "")

# DeepSeek API
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
