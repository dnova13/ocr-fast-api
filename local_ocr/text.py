"""OCR 결과(상자 목록)를 문서 텍스트로 잇기."""

from __future__ import annotations

from local_ocr.engine import OcrText


def raw_text(texts: list[OcrText]) -> str:
    """OCR이 돌려준 그대로: 반환 순서대로 상자 하나를 한 줄로 잇습니다 (정리 없음)."""
    return "\n".join(t.text for t in texts)


def to_text(
    texts: list[OcrText],
    line_overlap: float = 0.5,
    column_gap: float = 1.5,
    paragraph_gap: float = 1.0,
) -> str:
    """상자 좌표로 줄과 문단을 되살려 문서 텍스트로 만듭니다.

    규칙 (기준은 모두 글자 높이에 대한 비율이라 이미지 크기와 상관없음)
    1) 같은 줄: 세로로 겹친 길이가 두 상자 중 낮은 쪽 높이의 line_overlap 이상이면 같은 줄.
       자필처럼 y가 흔들려도 겹침으로 판단해서 버팁니다.
    2) 줄 안: 왼쪽부터 잇습니다. 상자 사이가 줄 높이의 column_gap배보다 넓으면(표 칸 등) 탭, 아니면 공백.
    3) 문단: 윗줄 아래와 다음 줄 위 사이가 평소 줄 높이의 paragraph_gap배보다 넓으면 빈 줄을 넣습니다.
    """
    from statistics import median

    items = sorted((t for t in texts if t.h > 0), key=lambda t: t.cy)
    if not items:
        return ""

    lines: list[list[OcrText]] = []
    for t in items:
        best, best_ratio = None, 0.0
        for line in lines[-3:]:  # 최근 몇 줄만 보면 충분 (위에서 아래로 훑음)
            y0 = median(b.y0 for b in line)
            y1 = median(b.y1 for b in line)
            overlap = min(t.y1, y1) - max(t.y0, y0)
            ratio = overlap / min(t.h, y1 - y0) if overlap > 0 else 0.0
            if ratio > best_ratio:
                best, best_ratio = line, ratio
        if best is not None and best_ratio >= line_overlap:
            best.append(t)
        else:
            lines.append([t])

    lines.sort(key=lambda line: median(b.cy for b in line))
    line_h = median(b.h for b in items)
    out: list[str] = []
    prev_bottom = None
    for line in lines:
        line.sort(key=lambda b: b.x0)
        top = min(b.y0 for b in line)
        if prev_bottom is not None and top - prev_bottom > line_h * paragraph_gap:
            out.append("")
        parts = [line[0].text]
        for a, b in zip(line, line[1:]):
            parts.append("\t" if b.x0 - a.x1 > line_h * column_gap else " ")
            parts.append(b.text)
        out.append("".join(parts))
        prev_bottom = max(b.y1 for b in line)
    return "\n".join(out)
