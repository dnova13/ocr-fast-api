"""local-ocr 웹 화면과 API.

- /          화면 (static/index.html): 텍스트 정리 / 로그 탭
- /api/*     OCR API
- /docs      API 문서 (Swagger)

실행: .venv/bin/python -m app.main   또는   .venv/bin/uvicorn app.main:app --port 8100
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from app.api.router import api_router
from app.core.config import settings

INDEX_HTML = Path(__file__).resolve().parent / "static" / "index.html"

app = FastAPI(title="local-ocr", description="로컬 OCR 결과 확인 (PaddleOCR, 외부 API 없음)")
app.include_router(api_router)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(INDEX_HTML)


def run() -> None:
    import uvicorn

    uvicorn.run(app, host=settings.host, port=settings.port)


if __name__ == "__main__":
    run()
