"""웹 화면·API 테스트 (local_ocr_web). 실행: .venv/bin/pytest"""

from __future__ import annotations

import io

import pytest
from PIL import Image, ImageDraw, ImageFont

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app)


@pytest.fixture(scope="module")
def png() -> bytes:
    img = Image.new("RGB", (700, 120), "white")
    ImageDraw.Draw(img).text((30, 30), "CHEST  104  108", fill="black", font=ImageFont.load_default(size=48))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def test_index_page():
    r = client.get("/")
    assert r.status_code == 200
    assert "정리본" in r.text and "print 로그" in r.text


def test_models():
    r = client.get("/api/models")
    assert r.status_code == 200
    names = [m["name"] for m in r.json()]
    assert names[0] == "korean_PP-OCRv5_mobile_rec" and r.json()[0]["default"] is True


def test_health():
    assert client.get("/api/health").json() == {"status": "ok"}


def test_ocr_returns_log_and_texts(png, capsys):
    r = client.post("/api/ocr", files={"file": ("chart.png", png, "image/png")}, data={"min_score": "0.5"})
    assert r.status_code == 200
    d = r.json()
    assert d["kind"] == "image" and (d["width"], d["height"]) == (700, 120)
    assert d["log"].startswith("== chart.png: 글자 ")
    assert "104" in d["log"] and any("104" in t["text"] for t in d["texts"])
    assert len(d["log"].strip().splitlines()) == len(d["texts"]) + 1  # 머리 줄 + 글자마다 한 줄
    assert d["log"] in capsys.readouterr().out  # 서버 콘솔에도 같은 로그
    assert d["raw_text"] == "\n".join(t["text"] for t in d["texts"])
    assert "104" in d["text"] and "\n" not in d["text"]  # 한 줄짜리 이미지는 정리해도 한 줄


def test_min_score_marks_low_lines(png):
    d = client.post("/api/ocr", files={"file": ("c.png", png, "image/png")}, data={"min_score": "1.01"}).json()
    lines = d["log"].strip().splitlines()[1:]
    assert lines and all(ln.startswith("x") for ln in lines)
    assert len(d["texts"]) == len(lines)  # 기준은 표시용, 결과는 거르지 않음


@pytest.mark.parametrize(
    "files,data,status",
    [
        ({"file": ("bad.png", b"not an image", "image/png")}, {}, 400),
        ({"file": ("empty.png", b"", "image/png")}, {}, 400),
        ({"file": ("x.png", b"x", "image/png")}, {"rec_model": "unknown_model"}, 400),
        ({}, {}, 422),
    ],
    ids=["broken", "empty", "unknown-model", "no-file"],
)
def test_errors(files, data, status):
    r = client.post("/api/ocr", files=files, data=data)
    assert r.status_code == status
    assert "detail" in r.json()


def test_too_large():
    r = client.post("/api/ocr", files={"file": ("big.png", b"0" * (10 * 1024 * 1024 + 1), "image/png")})
    assert r.status_code == 413
