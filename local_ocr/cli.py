"""명령줄: python -m local_ocr 이미지 [...] / local-ocr 이미지 [...]"""

from __future__ import annotations

import argparse
import json
import time
from dataclasses import asdict
from pathlib import Path

from local_ocr.engine import OcrConfig, recognize
from local_ocr.log import format_log
from local_ocr.text import to_text


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="local-ocr", description="이미지의 OCR 결과(글자, 확신도, 위치)를 출력합니다.")
    p.add_argument("images", nargs="+", type=Path)
    p.add_argument("--min-score", type=float, default=0.5, help="이 확신도 미만은 로그 앞에 x 표시 (기본 0.5)")
    p.add_argument("--det-model", default=OcrConfig.det_model)
    p.add_argument("--rec-model", default=OcrConfig.rec_model)
    out = p.add_mutually_exclusive_group()
    out.add_argument("--json", action="store_true", help="JSON으로 출력")
    out.add_argument("--text", action="store_true", help="좌표로 줄·문단을 정리한 텍스트로 출력 (to_text)")
    args = p.parse_args(argv)
    config = OcrConfig(det_model=args.det_model, rec_model=args.rec_model)

    for path in args.images:
        start = time.perf_counter()
        texts = recognize(path, config)
        sec = time.perf_counter() - start
        if args.json:
            print(json.dumps({"image": str(path), "seconds": round(sec, 2), "texts": [asdict(t) for t in texts]}, ensure_ascii=False))
        elif args.text:
            print(f"== {path.name}\n{to_text(texts)}\n")
        else:
            print(format_log(path.name, texts, sec, args.min_score))


if __name__ == "__main__":
    main()
