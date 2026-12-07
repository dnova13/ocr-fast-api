"""OCR 결과를 사람이 읽는 로그로 만들기 (명령줄·웹 화면 공용)."""

from __future__ import annotations

from local_ocr.engine import OcrText


def format_log(name: str, texts: list[OcrText], seconds: float, min_score: float = 0.5) -> str:
    """OCR 결과를 사람이 읽는 로그 문자열로 만듭니다.

    순서는 recognize가 돌려준 순서(PaddleOCR 출력 순) 그대로이고, 앞 번호가 그 순서입니다.
    확신도가 min_score 미만이면 번호 앞에 x를 붙입니다.
    """
    low = sum(t.score < min_score for t in texts)
    lines = [f"== {name}: 글자 {len(texts)}개, 확신도 {min_score} 미만 {low}개, {seconds:.1f}초"]
    for i, t in enumerate(texts):
        mark = "x" if t.score < min_score else " "
        lines.append(f"{mark}{i:3d}  {t.score:.3f}  ({t.x0:5.0f},{t.y0:5.0f})-({t.x1:5.0f},{t.y1:5.0f})  {t.text}")
    return "\n".join(lines) + "\n"
