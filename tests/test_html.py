"""HTML 텍스트 추출 (local_ocr.html_text, 웹 API)."""

from __future__ import annotations

import pytest

from local_ocr import extract_html, html_to_text, read_html
from local_ocr.cli import main

SAMPLE = """<!doctype html><html><head><title>숨김</title><style>p{}</style></head><body>
<div>앞 글자<p>문단 <b>굵게</b><br>둘째</p>뒤 글자
<ul><li>하나</li><li>둘 <i>셋</i></li></ul></div>
<h2>제목</h2>
<table><caption>표</caption><tr><th>S</th><th>M</th></tr><tr><td>1</td><td>2</td></tr></table>
<p hidden>안 보임</p><script>var x = 1;</script><!-- 주석 -->
<p>끝</p></body></html>"""


def test_extract_blocks():
    blocks = extract_html(SAMPLE)
    assert [(b.tag, b.text) for b in blocks] == [
        ("div", "앞 글자"), ("p", "문단 굵게 둘째"), ("div", "뒤 글자"),
        ("li", "하나"), ("li", "둘 셋"), ("h2", "제목"), ("caption", "표"),
        ("tr", "S\tM"), ("tr", "1\t2"), ("p", "끝"),
    ]


def test_html_to_text_gaps():
    text = html_to_text(extract_html(SAMPLE))
    assert text == "앞 글자\n문단 굵게 둘째\n뒤 글자\n하나\n둘 셋\n\n제목\n표\n\nS\tM\n1\t2\n\n끝"


def test_bytes_and_encoding():
    data = '<meta charset="euc-kr"><p>한글</p>'.encode("cp949")
    assert extract_html(data)[0].text == "한글"


def test_log_format():
    _, log, _ = read_html("<p>a</p><td>b</td>", "x.html")
    lines = log.splitlines()
    assert lines[0].startswith("== x.html: 블록 2개")
    assert lines[1].split() == ["0", "p", "a"]


def test_cli_html(tmp_path, capsys):
    f = tmp_path / "a.html"
    f.write_text("<h1>제목</h1><p>본문</p>", encoding="utf-8")
    main(["--text", str(f)])
    assert "제목\n본문" in capsys.readouterr().out


pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app)


@pytest.mark.parametrize("name,ctype", [("page.html", "text/html"), ("page.bin", "application/octet-stream")])
def test_api_html(name, ctype, capsys):
    res = client.post("/api/ocr", files={"file": (name, SAMPLE.encode(), ctype)})
    assert res.status_code == 200
    body = res.json()
    assert body["kind"] == "html"
    assert body["raw_text"] == SAMPLE
    assert body["text"].startswith("앞 글자")
    assert {"tag": "tr", "text": "S\tM"} in body["blocks"]
    assert body["texts"] == [] and body["width"] is None
    assert "블록 10개" in capsys.readouterr().out
