import logging
import os
import time
from logging.handlers import RotatingFileHandler

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import UPLOAD_DIR, BASE_DIR
from app.models.database import init_db

LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        RotatingFileHandler(
            os.path.join(LOG_DIR, "app.log"),
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=5,
            encoding="utf-8",
        ),
    ],
)
logger = logging.getLogger(__name__)

app = FastAPI(title="OCR Grading System", version="2.0.0")


# ── Request logging middleware ──
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    duration = time.time() - start
    logger.info(
        "%s %s -> %d (%.2fs)",
        request.method, request.url.path, response.status_code, duration,
    )
    return response


from app.api.exams import router as exams_router
from app.api.grading import router as grading_router
from app.api.analysis import router as analysis_router
from app.api.prompts import router as prompts_router

app.include_router(exams_router, prefix="/api/exams", tags=["exams"])
app.include_router(grading_router, prefix="/api/grading", tags=["grading"])
app.include_router(analysis_router, prefix="/api/analysis", tags=["analysis"])
app.include_router(prompts_router, prefix="/api/prompts", tags=["prompts"])

static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.isdir(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.on_event("startup")
def startup():
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    init_db()
    logger.info("Database initialized")


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled exception: %s", exc)
    return JSONResponse(status_code=500, content={"detail": str(exc)})


@app.get("/")
def index():
    return FileResponse("app/static/index.html")


@app.get("/health")
def health():
    return {"status": "ok"}
