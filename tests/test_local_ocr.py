"""local_ocr 테스트. 샘플 이미지는 테스트가 직접 그립니다 (외부 파일 없음).

실행: .venv/bin/pytest
첫 실행 때 기본 모델을 ~/.paddlex 에 내려받습니다.
"""

from __future__ import annotations

import io
import json
import threading
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from local_ocr import OcrConfig, OcrImageError, OcrText, get_engine, raw_text, recognize, to_text
from local_ocr.cli import main

KOREAN_FONTS = [
    "/System/Library/Fonts/AppleSDGothicNeo.ttc",  # macOS
    "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",  # Linux (fonts-nanum)
]


def _draw(lines: list[str], font: ImageFont.ImageFont) -> Image.Image:
    img = Image.new("RGB", (900, 90 * len(lines) + 40), "white")
    d = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        d.text((30, 30 + i * 90), line, fill="black", font=font)
    return img


@pytest.fixture(scope="session")
def sample() -> Image.Image:
    return _draw(["SIZE  M  L", "CHEST  104  108"], ImageFont.load_default(size=48))


@pytest.fixture(scope="session")
def sample_path(sample, tmp_path_factory) -> Path:
    p = tmp_path_factory.mktemp("img") / "sample.png"
    sample.save(p)
    return p


@pytest.fixture(scope="session")
def baseline(sample_path) -> list[OcrText]:
    return recognize(sample_path)


def _texts(items: list[OcrText]) -> list[str]:
    return [t.text for t in items]


# ---------------------------------------------------------------- 인식

def test_reads_text(baseline):
    joined = " ".join(_texts(baseline)).upper()
    for word in ["SIZE", "CHEST", "104", "108"]:
        assert word in joined


def test_result_fields(baseline):
    for t in baseline:
        assert isinstance(t.text, str) and t.text
        assert 0.0 <= t.score <= 1.0
        assert t.x0 < t.x1 and t.y0 < t.y1
        assert t.x0 < t.cx < t.x1 and t.y0 < t.cy < t.y1
        assert t.w == pytest.approx(t.x1 - t.x0) and t.h == pytest.approx(t.y1 - t.y0)


def test_blank_image_returns_empty():
    assert recognize(Image.new("RGB", (400, 200), "white")) == []


@pytest.mark.skipif(not any(Path(f).exists() for f in KOREAN_FONTS), reason="한글 글꼴 없음")
def test_reads_korean():
    font_path = next(f for f in KOREAN_FONTS if Path(f).exists())
    img = _draw(["가슴둘레  어깨너비"], ImageFont.truetype(font_path, 48))
    joined = "".join(_texts(recognize(img))).replace(" ", "")
    assert "가슴둘레" in joined and "어깨너비" in joined


# ---------------------------------------------------------------- 입력 형식

@pytest.mark.parametrize("kind", ["bytes", "bytearray", "str", "Path", "PIL", "rgb", "rgba"])
def test_input_formats_give_same_result(kind, sample, sample_path, baseline):
    image = {
        "bytes": lambda: sample_path.read_bytes(),
        "bytearray": lambda: bytearray(sample_path.read_bytes()),
        "str": lambda: str(sample_path),
        "Path": lambda: sample_path,
        "PIL": lambda: sample,
        "rgb": lambda: np.array(sample),
        "rgba": lambda: np.array(sample.convert("RGBA")),
    }[kind]()
    assert _texts(recognize(image)) == _texts(baseline)


def test_grayscale_array(sample):
    joined = " ".join(_texts(recognize(np.array(sample.convert("L"))))).upper()
    assert "CHEST" in joined


@pytest.mark.parametrize(
    "bad",
    [b"not an image", 123, np.zeros((4, 4, 5), dtype=np.uint8), np.zeros(10, dtype=np.uint8), "/no/such/file.png"],
    ids=["junk-bytes", "int", "5-channel", "1d-array", "missing-file"],
)
def test_invalid_input_raises(bad):
    with pytest.raises(OcrImageError):
        recognize(bad)


# ---------------------------------------------------------------- 옵션

def test_min_score_filters(sample_path, baseline):
    threshold = sorted(t.score for t in baseline)[len(baseline) // 2]
    kept = recognize(sample_path, min_score=threshold)
    assert kept and all(t.score >= threshold for t in kept)
    assert len(kept) <= len(baseline)
    assert recognize(sample_path, min_score=1.01) == []


def test_config_identity():
    assert OcrConfig() == OcrConfig()
    assert hash(OcrConfig()) == hash(OcrConfig())
    assert OcrConfig(rec_model="en_PP-OCRv5_mobile_rec") != OcrConfig()


def test_engine_is_reused(baseline):
    assert get_engine() is get_engine(OcrConfig())


def test_concurrent_calls(sample_path, baseline):
    results: list[list[str]] = []
    threads = [threading.Thread(target=lambda: results.append(_texts(recognize(sample_path)))) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert results == [_texts(baseline)] * 3


# ---------------------------------------------------------------- 명령줄

def test_cli_text(sample_path, capsys):
    main([str(sample_path), "--min-score", "0.5"])
    out = capsys.readouterr().out
    assert "sample.png" in out and "CHEST" in out.upper()


def test_cli_json(sample_path, capsys):
    main([str(sample_path), "--json"])
    data = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert data["image"] == str(sample_path)
    assert {"text", "score", "x0", "y0", "x1", "y1"} <= set(data["texts"][0])


def test_cli_text(sample_path, capsys):
    main([str(sample_path), "--text"])
    out = capsys.readouterr().out
    assert "SIZE" in out.upper() and "CHEST" in out.upper()


# ---------------------------------------------------------------- 텍스트로 정리 (좌표만 쓰므로 OCR 없이 검사)

def _t(text, x0, y0, x1, y1):
    return OcrText(text, 1.0, x0, y0, x1, y1)


def test_raw_text_keeps_return_order():
    ts = [_t("B", 100, 0, 150, 30), _t("A", 0, 0, 50, 30)]
    assert raw_text(ts) == "B\nA"


def test_to_text_same_line_by_overlap():
    # 같은 줄인데 반환 순서가 뒤섞이고 y가 조금 흔들려도(자필) 왼쪽부터 한 줄로
    ts = [_t("world", 70, 4, 140, 34), _t("hello", 0, 0, 60, 30)]
    assert to_text(ts) == "hello world"


def test_to_text_wide_gap_is_tab():
    ts = [_t("메시지", 0, 0, 80, 30), _t("26.6만", 300, 0, 380, 30), _t("53.2%", 390, 0, 470, 30)]
    assert to_text(ts) == "메시지\t26.6만 53.2%"


def test_to_text_lines_and_paragraphs():
    ts = [
        _t("첫 줄", 0, 0, 100, 30),
        _t("둘째 줄", 0, 38, 120, 68),  # 줄 간격 좁음 → 같은 문단
        _t("새 문단", 0, 130, 120, 160),  # 간격 넓음 → 빈 줄
    ]
    assert to_text(ts) == "첫 줄\n둘째 줄\n\n새 문단"


def test_to_text_small_overlap_is_new_line():
    ts = [_t("위", 0, 0, 50, 30), _t("아래", 60, 22, 110, 52)]  # 8px만 겹침 (30% 미만)
    assert to_text(ts) == "위\n아래"


def test_to_text_empty():
    assert to_text([]) == "" and raw_text([]) == ""
