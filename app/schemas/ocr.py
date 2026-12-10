"""API 응답 모델."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class OcrTextOut(BaseModel):
    text: str
    score: float = Field(description="확신도 0~1")
    x0: float
    y0: float
    x1: float
    y1: float


class HtmlBlockOut(BaseModel):
    tag: str = Field(description="이 줄이 나온 태그 (표 행은 tr)")
    text: str


class OcrResponse(BaseModel):
    kind: Literal["image", "html"] = Field(description="image: OCR, html: 태그에서 바로 추출")
    name: str = Field(description="파일 이름")
    width: int | None = None
    height: int | None = None
    seconds: float = Field(description="추출에 걸린 시간")
    min_score: float | None = Field(None, description="이미지: 로그에 x 표시하는 확신도 기준 (결과는 거르지 않음)")
    rec_model: str | None = None
    log: str = Field(description="print 로그 (서버 콘솔에도 같은 내용)")
    raw_text: str = Field(description="이미지: OCR 반환 순서대로 상자 하나 = 한 줄 / HTML: 원본 소스")
    text: str = Field(description="정리본. 이미지: to_text, HTML: html_to_text")
    texts: list[OcrTextOut] = Field(default_factory=list, description="이미지: 글자 상자 목록 (반환 순서)")
    blocks: list[HtmlBlockOut] = Field(default_factory=list, description="HTML: 추출한 블록 목록")


class ModelOption(BaseModel):
    name: str
    label: str
    default: bool
