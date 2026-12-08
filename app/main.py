"""FastAPI entry point for the local LXP AI web application."""
from pathlib import Path
import time
from collections import defaultdict, deque

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from app.config import WEB_DIR, INDEX_FILE, DATASET_FILE, MAX_QUESTION_LENGTH
from app.services.answer_service import answer_question, check_ollama, ServiceUnavailable

app = FastAPI(title="LXP AI", version="1.0.0", docs_url=None, redoc_url=None)

# Lightweight per-process guard against accidental request floods on localhost.
_requests = defaultdict(deque)

class ChatMessage(BaseModel):
    role: str
    content: str = Field(min_length=1, max_length=4000)

    @field_validator("role")
    @classmethod
    def valid_role(cls, value: str) -> str:
        if value not in {"user", "assistant"}:
            raise ValueError("Недопустимая роль сообщения.")
        return value


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=MAX_QUESTION_LENGTH)
    history: list[ChatMessage] = Field(default_factory=list, max_length=12)

    @field_validator("question")
    @classmethod
    def question_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Вопрос не может быть пустым.")
        return value

@app.middleware("http")
async def local_security_headers(request: Request, call_next):
    host = request.headers.get("host", "").split(":")[0].strip("[]").lower()
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > 10000:
        return JSONResponse(status_code=413, content={"detail": "Запрос слишком большой."})
    if host not in {"127.0.0.1", "localhost", "::1"}:
        return JSONResponse(
            status_code=400,
            content={"detail": "Разрешён только локальный доступ."},
        )
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = "default-src 'self'; connect-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    response.headers["Cache-Control"] = "no-store"
    return response

@app.get("/api/health")
def health():
    ollama = check_ollama()
    return {
        "status": "ok" if (
            INDEX_FILE.exists()
            and ollama["available"]
            and ollama["chat_model_available"]
            and ollama["embedding_model_available"]
        ) else "degraded",
        "index_exists": INDEX_FILE.exists(),
        "dataset_exists": DATASET_FILE.exists(),
        "ollama": ollama,
    }

@app.post("/api/chat")
def chat(payload: ChatRequest, request: Request):
    client = request.client.host if request.client else "unknown"
    now = time.monotonic()
    queue = _requests[client]
    while queue and now - queue[0] > 60:
        queue.popleft()
    if len(queue) >= 12:
        raise HTTPException(status_code=429, detail="Слишком много запросов. Подождите минуту.")
    queue.append(now)
    try:
        return answer_question(payload.question, [item.model_dump() for item in payload.history])
    except ServiceUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        # Do not expose stack traces, paths, or credentials to the browser.
        raise HTTPException(status_code=500, detail="Внутренняя ошибка обработки вопроса.") from exc

@app.get("/")
def home():
    index = WEB_DIR / "index.html"
    if not index.exists():
        raise HTTPException(status_code=404, detail="Файлы интерфейса не найдены.")
    return FileResponse(index)

app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")
