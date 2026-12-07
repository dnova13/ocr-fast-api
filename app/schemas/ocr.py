"""API 응답 모델."""

from __future__ import annotations

from pydantic import BaseModel, Field


class OcrTextOut(BaseModel):
    text: str
    score: float = Field(description="확신도 0~1")
    x0: float
    y0: float
    x1: float
    y1: float


class OcrResponse(BaseModel):
    name: str = Field(description="파일 이름")
    width: int
    height: int
    seconds: float = Field(description="OCR에 걸린 시간")
    min_score: float = Field(description="로그에 x 표시하는 확신도 기준 (결과는 거르지 않음)")
    rec_model: str
    log: str = Field(description="print 로그 (서버 콘솔에도 같은 내용)")
    raw_text: str = Field(description="OCR이 돌려준 그대로: 반환 순서대로 상자 하나 = 한 줄")
    text: str = Field(description="to_text: 좌표로 줄·문단을 정리한 텍스트")
    texts: list[OcrTextOut] = Field(description="글자 상자 목록 (반환 순서)")


class ModelOption(BaseModel):
    name: str
    label: str
    default: bool
