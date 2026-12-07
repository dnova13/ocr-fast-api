"""로컬 OCR 공통 모듈 (PaddleOCR 래퍼).

이미지에서 글자, 확신도, 위치를 읽습니다. 모델은 처음 한 번만 내려받고 추론은 로컬에서 합니다.

    from local_ocr import recognize, to_text, OcrConfig

    texts = recognize("chart.png")                 # 바이트, 경로, PIL, numpy 배열
    print(to_text(texts))                          # 좌표로 줄·문단을 되살린 텍스트
    texts = recognize(data, OcrConfig(rec_model="en_PP-OCRv5_mobile_rec"), min_score=0.5)
"""

from local_ocr.engine import OcrConfig, OcrImageError, OcrText, get_engine, recognize
from local_ocr.log import format_log
from local_ocr.text import raw_text, to_text

__all__ = ["OcrConfig", "OcrText", "OcrImageError", "get_engine", "recognize", "format_log", "raw_text", "to_text"]
