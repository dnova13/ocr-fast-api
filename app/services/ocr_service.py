"""텍스트 추출: 이미지는 OCR, HTML은 태그에서 바로. 둘 다 로그·텍스트를 같은 모양으로 돌려줌."""

from __future__ import annotations

import io
import time
from dataclasses import asdict

from bs4 import UnicodeDammit

from local_ocr import OcrConfig, OcrImageError, format_log, html_to_text, raw_text, read_html, recognize, to_text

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
        raise OcrServiceError(413, f"{settings.max_upload_bytes // (1024 * 1024)}MB 이하 파일만 받습니다.")


def is_html(data: bytes, filename: str, content_type: str | None) -> bool:
    """확장자, Content-Type, 앞부분 내용 중 하나라도 HTML이면 HTML로 봅니다."""
    if filename.lower().endswith((".html", ".htm")) or (content_type or "").startswith("text/html"):
        return True
    head = data[:1024].lstrip(b"\xef\xbb\xbf \t\r\n").lower()  # BOM, 공백 제거
    return head.startswith(b"<") and any(t in head for t in (b"<!doctype html", b"<html", b"<body", b"<div", b"<table", b"<p"))


def run_html(data: bytes, name: str) -> dict:
    blocks, log, seconds = read_html(data, name)
    print(log, flush=True)
    source = UnicodeDammit(data, ["utf-8", "cp949"]).unicode_markup or ""
    return {
        "kind": "html",
        "name": name,
        "seconds": round(seconds, 2),
        "log": log,
        "raw_text": source,
        "text": html_to_text(blocks),
        "blocks": [{"tag": b.tag, "text": b.text} for b in blocks],
    }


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
        "kind": "image",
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
