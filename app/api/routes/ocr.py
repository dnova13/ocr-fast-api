"""OCR API."""

from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.core.config import settings
from app.schemas.ocr import ModelOption, OcrResponse
from app.services import ocr_service

router = APIRouter(tags=["ocr"])
DEFAULT_MODEL = next(iter(settings.rec_models))


@router.post("/ocr", response_model=OcrResponse, summary="이미지 OCR 또는 HTML 텍스트 추출")
async def ocr(
    file: UploadFile = File(..., description="이미지(png, jpg, webp 등) 또는 HTML"),
    min_score: float = Form(0.5, ge=0, le=1.5, description="로그에 x 표시하는 확신도 기준"),
    rec_model: str = Form(DEFAULT_MODEL, description="인식 모델 (GET /api/models)"),
) -> dict:
    """파일 하나를 읽어 print 로그, 원본, 정리본을 돌려줍니다. HTML은 OCR 없이 태그에서 바로 뽑습니다."""
    data = await file.read()
    name = file.filename or "image"
    try:
        ocr_service.validate(data, rec_model)
        if ocr_service.is_html(data, name, file.content_type):
            return await run_in_threadpool(ocr_service.run_html, data, name)
        return await run_in_threadpool(ocr_service.run_ocr, data, name, min_score, rec_model)
    except ocr_service.OcrServiceError as e:
        raise HTTPException(e.status_code, e.message) from e


@router.get("/models", response_model=list[ModelOption], summary="고를 수 있는 인식 모델")
def models() -> list[dict]:
    return [{"name": k, "label": v, "default": k == DEFAULT_MODEL} for k, v in settings.rec_models.items()]


@router.get("/health", summary="상태 확인")
def health() -> dict:
    return {"status": "ok"}
