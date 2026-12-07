"""PaddleOCR 엔진: 설정별 엔진 캐시와 글자 인식.

모델은 처음 한 번만 내려받고, 추론은 모두 로컬에서 합니다 (외부 API 없음).
"""

from __future__ import annotations

import io
import os
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Union

ImageInput = Union[bytes, bytearray, str, os.PathLike, Any]  # Any: PIL.Image.Image, numpy.ndarray


@dataclass(frozen=True)
class OcrConfig:
    """PaddleOCR 설정. 같은 설정이면 엔진을 한 번만 만들어 재사용합니다.

    모델 이름을 주면 PaddleOCR의 lang 인자는 무시되므로, 언어는 rec_model로 고릅니다.
    예: korean_PP-OCRv5_mobile_rec(한국어+영어+숫자), en_PP-OCRv5_mobile_rec(영어),
        PP-OCRv5_mobile_rec / PP-OCRv5_server_rec(중국어·영어·일본어, server는 크고 정확)
    """

    det_model: str = "PP-OCRv5_mobile_det"  # 글자 위치 찾기 (server_det는 크고 정확)
    rec_model: str = "korean_PP-OCRv5_mobile_rec"  # 글자 읽기
    doc_orientation: bool = False  # 문서 전체 회전 보정 (사진·스캔이면 True)
    doc_unwarping: bool = False  # 휘어진 문서 펴기 (사진이면 True)
    textline_orientation: bool = False  # 줄 단위 180도 회전 보정
    enable_mkldnn: bool = False  # CPU 가속(oneDNN). Paddle 3.3 조합에서 실행 오류가 있어 기본 끔


@dataclass
class OcrText:
    text: str
    score: float  # 확신도 0~1
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2

    @property
    def w(self) -> float:
        return self.x1 - self.x0

    @property
    def h(self) -> float:
        return self.y1 - self.y0


class OcrImageError(ValueError):
    """이미지를 열 수 없을 때."""


_engines: dict[OcrConfig, Any] = {}
_locks: dict[OcrConfig, threading.Lock] = {}
_registry_lock = threading.Lock()


def get_engine(config: OcrConfig | None = None):
    """설정별 PaddleOCR 엔진. 로딩이 무거워서 처음 한 번만 만들고 재사용합니다."""
    config = config or OcrConfig()
    with _registry_lock:
        if config not in _engines:
            # 모델 다운로드 위치 (첫 실행 때만 사용). BOS가 안 되면 다음 다운로드 서버로 넘어갑니다.
            os.environ.setdefault("PADDLE_PDX_MODEL_SOURCE", "BOS")
            os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
            from paddleocr import PaddleOCR

            _engines[config] = PaddleOCR(
                text_detection_model_name=config.det_model,
                text_recognition_model_name=config.rec_model,
                use_doc_orientation_classify=config.doc_orientation,
                use_doc_unwarping=config.doc_unwarping,
                use_textline_orientation=config.textline_orientation,
                enable_mkldnn=config.enable_mkldnn,
            )
            _locks[config] = threading.Lock()
        return _engines[config]


def recognize(image: ImageInput, config: OcrConfig | None = None, min_score: float = 0.0) -> list[OcrText]:
    """이미지의 글자를 읽어 위에서 아래 순서(PaddleOCR 출력 순)로 돌려줍니다.

    image: 바이트, 파일 경로(str/Path), PIL 이미지, numpy 배열(RGB 또는 흑백) 중 하나.
    min_score: 이 확신도 미만인 글자는 뺍니다 (기본 0 = 모두).
    """
    config = config or OcrConfig()
    bgr = _to_bgr_array(image)
    engine = get_engine(config)
    with _locks[config]:  # PaddleOCR 예측은 스레드 안전하지 않음
        results = engine.predict(bgr)
    if not results:
        return []
    r = results[0]
    out = []
    for t, s, b in zip(r["rec_texts"], r["rec_scores"], r["rec_boxes"]):
        text, score = str(t).strip(), float(s)
        if text and score >= min_score:
            out.append(OcrText(text, score, *map(float, b)))
    return out


def _to_bgr_array(image: ImageInput):
    """여러 입력 형식을 PaddleOCR이 받는 BGR numpy 배열로 바꿉니다."""
    import numpy as np
    from PIL import Image, UnidentifiedImageError

    if isinstance(image, np.ndarray):
        arr = image
        if arr.ndim == 2:
            arr = np.stack([arr] * 3, axis=-1)
        elif arr.ndim != 3 or arr.shape[2] not in (3, 4):
            raise OcrImageError(f"지원하지 않는 배열 모양입니다: {arr.shape}")
        return np.ascontiguousarray(arr[:, :, :3][:, :, ::-1])  # RGB(A) → BGR

    try:
        if isinstance(image, Image.Image):
            pil = image
        elif isinstance(image, (bytes, bytearray)):
            pil = Image.open(io.BytesIO(image))
        elif isinstance(image, (str, os.PathLike)):
            pil = Image.open(Path(image))
        else:
            raise OcrImageError(f"지원하지 않는 이미지 입력입니다: {type(image).__name__}")
        return np.array(pil.convert("RGB"))[:, :, ::-1]
    except (UnidentifiedImageError, OSError) as e:
        raise OcrImageError("이미지 파일을 열 수 없습니다.") from e
