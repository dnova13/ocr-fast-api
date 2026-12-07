"""설정. 환경 변수로 바꿀 수 있습니다."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    host: str = os.getenv("HOST", "0.0.0.0")
    port: int = int(os.getenv("PORT", "8100"))
    max_upload_bytes: int = int(os.getenv("MAX_UPLOAD_MB", "10")) * 1024 * 1024
    # 화면에서 고를 수 있는 인식 모델 (처음 고르면 그때 내려받음). 첫 번째가 기본값.
    rec_models: dict[str, str] = field(default_factory=lambda: {
        "korean_PP-OCRv5_mobile_rec": "한국어 + 영어 + 숫자",
        "en_PP-OCRv5_mobile_rec": "영어",
        "PP-OCRv5_mobile_rec": "중국어 · 영어 · 일본어",
    })


settings = Settings()
