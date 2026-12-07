"""OCR 실행: 입력 검사 → local_ocr 인식 → 로그·텍스트 만들기."""

from __future__ import annotations

import io
import time
from dataclasses import asdict

from local_ocr import OcrConfig, OcrImageError, format_log, raw_text, recognize, to_text

from app.core.config import settings


class OcrServiceError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def validate(data: bytes, rec_model: str) -> None:
    if rec_model not in settings.rec_models:
        raise OcrServiceError(400, f"지원하지 않는 모델입니다: {rec_model}")
    if not data:
        raise OcrServiceError(400, "빈 파일입니다.")
    if len(data) > settings.max_upload_bytes:
        raise OcrServiceError(413, f"{settings.max_upload_bytes // (1024 * 1024)}MB 이하 이미지만 받습니다.")


def run_ocr(data: bytes, name: str, min_score: float, rec_model: str) -> dict:
    """무거운 동기 작업 (3~6초). 라우터에서 스레드풀로 돌려 이벤트 루프를 막지 않습니다."""
    from PIL import Image

    start = time.perf_counter()
    try:
        texts = recognize(data, OcrConfig(rec_model=rec_model))
        width, height = Image.open(io.BytesIO(data)).size
    except OcrImageError as e:
        raise OcrServiceError(400, str(e)) from e
    seconds = time.perf_counter() - start

    log = format_log(name, texts, seconds, min_score)
    print(log, flush=True)  # 서버 콘솔에도 같은 로그
    return {
        "name": name,
        "width": width,
        "height": height,
        "seconds": round(seconds, 2),
        "min_score": min_score,
        "rec_model": rec_model,
        "log": log,
        "raw_text": raw_text(texts),
        "text": to_text(texts),
        "texts": [asdict(t) for t in texts],
    }
