"""OCR API."""

from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.core.config import settings
from app.schemas.ocr import ModelOption, OcrResponse
from app.services import ocr_service

router = APIRouter(tags=["ocr"])
DEFAULT_MODEL = next(iter(settings.rec_models))


@router.post("/ocr", response_model=OcrResponse, summary="이미지 OCR")
async def ocr(
    file: UploadFile = File(..., description="이미지 (png, jpg, webp 등)"),
    min_score: float = Form(0.5, ge=0, le=1.5, description="로그에 x 표시하는 확신도 기준"),
    rec_model: str = Form(DEFAULT_MODEL, description="인식 모델 (GET /api/models)"),
) -> dict:
    """이미지 하나를 읽어 print 로그, 원본 텍스트, 정리한 텍스트, 글자 상자 목록을 돌려줍니다."""
    data = await file.read()
    try:
        ocr_service.validate(data, rec_model)
        return await run_in_threadpool(ocr_service.run_ocr, data, file.filename or "image", min_score, rec_model)
    except ocr_service.OcrServiceError as e:
        raise HTTPException(e.status_code, e.message) from e


@router.get("/models", response_model=list[ModelOption], summary="고를 수 있는 인식 모델")
def models() -> list[dict]:
    return [{"name": k, "label": v, "default": k == DEFAULT_MODEL} for k, v in settings.rec_models.items()]


@router.get("/health", summary="상태 확인")
def health() -> dict:
    return {"status": "ok"}
