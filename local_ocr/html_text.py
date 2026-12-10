"""HTML에서 텍스트 추출 (OCR 없이 태그를 직접 읽음).

    from local_ocr import extract_html, html_to_text

    blocks = extract_html(open("page.html", "rb").read())
    print(html_to_text(blocks))

규칙
- script, style 등 화면에 안 보이는 태그는 버림
- 블록 태그(p, h1~h6, li, div 등) 하나 = 한 줄. 안에 다른 블록이 있으면 더 안쪽으로 내려감
- 표는 행(tr) 하나 = 한 줄, 칸 사이는 탭
- 제목(h1~h6) 앞과, 표가 시작하고 끝날 때 빈 줄
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass

from bs4 import BeautifulSoup, NavigableString, Tag
from bs4.element import Comment, Doctype, ProcessingInstruction

SKIP_TAGS = {"script", "style", "noscript", "template", "head", "svg", "iframe", "object", "canvas", "select", "option"}
BLOCK_TAGS = {
    "address", "article", "aside", "blockquote", "body", "caption", "dd", "details", "dialog", "div", "dl", "dt",
    "fieldset", "figcaption", "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr",
    "html", "li", "main", "nav", "ol", "p", "pre", "section", "summary", "table", "tbody", "td", "tfoot", "th",
    "thead", "tr", "ul", "br", "button", "label",
}
HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
_SPACE = re.compile(r"\s+")


@dataclass
class HtmlBlock:
    tag: str   # 이 줄이 나온 태그 (표 행은 tr)
    text: str  # 표 행은 칸 사이가 탭


def _clean(s: str) -> str:
    return _SPACE.sub(" ", s).strip()


def _inline_text(node: Tag) -> str:
    """블록이 없는 요소의 글자. br은 공백으로."""
    parts = []
    for d in node.descendants:
        if isinstance(d, NavigableString) and not isinstance(d, (Comment, Doctype, ProcessingInstruction)):
            if not any(p.name in SKIP_TAGS for p in d.parents if isinstance(p, Tag)):
                parts.append(str(d))
        elif isinstance(d, Tag) and d.name == "br":
            parts.append(" ")
    return _clean("".join(parts))


def _has_block(node: Tag) -> bool:
    return any(isinstance(d, Tag) and d.name in BLOCK_TAGS and d.name != "br" for d in node.descendants)


def _walk(node: Tag, out: list[HtmlBlock]) -> None:
    name = node.name
    if name in SKIP_TAGS or node.get("hidden") is not None:
        return
    if name == "tr":
        cells = [_inline_text(c) if not _has_block(c) else " ".join(b.text for b in _collect(c))
                 for c in node.find_all(["td", "th"], recursive=False)]
        if any(cells):
            out.append(HtmlBlock("tr", "\t".join(cells)))
        return
    if name == "pre":
        text = node.get_text().strip("\n")
        if text.strip():
            out.append(HtmlBlock("pre", text))
        return
    if name in BLOCK_TAGS and not _has_block(node):
        text = _inline_text(node)
        if text:
            out.append(HtmlBlock(name, text))
        return
    # 블록이 섞인 컨테이너: 블록 사이에 흩어진 글자는 모아서 이 태그 이름으로 한 줄
    loose: list[str] = []

    def flush() -> None:
        text = _clean("".join(loose))
        if text:
            out.append(HtmlBlock(name, text))
        loose.clear()

    for child in node.children:
        if isinstance(child, (Comment, Doctype, ProcessingInstruction)):
            continue
        if isinstance(child, NavigableString):
            loose.append(str(child))
        elif isinstance(child, Tag):
            if child.name in BLOCK_TAGS or _has_block(child):
                flush()
                _walk(child, out)
            elif child.name not in SKIP_TAGS:
                loose.append(_inline_text(child) if child.name != "br" else " ")
                loose.append(" ")
    flush()


def _collect(node: Tag) -> list[HtmlBlock]:
    out: list[HtmlBlock] = []
    _walk(node, out)
    return out


def extract_html(html: str | bytes) -> list[HtmlBlock]:
    """HTML(문자열 또는 바이트, 인코딩 자동 감지)을 블록 목록으로."""
    soup = BeautifulSoup(html, "html.parser")
    out: list[HtmlBlock] = []
    for child in soup.contents:
        if isinstance(child, Tag):
            _walk(child, out)
        elif isinstance(child, NavigableString) and not isinstance(child, (Comment, Doctype, ProcessingInstruction)):
            if _clean(child):
                out.append(HtmlBlock("text", _clean(child)))
    return out


def html_to_text(blocks: list[HtmlBlock]) -> str:
    """블록을 줄로 잇기. 제목 앞, 표 앞뒤에 빈 줄."""
    lines: list[str] = []
    prev = None
    for b in blocks:
        gap = lines and (b.tag in HEADINGS or (b.tag == "tr") != (prev == "tr"))
        if gap and lines[-1] != "":
            lines.append("")
        lines.append(b.text)
        prev = b.tag
    return "\n".join(lines)


def format_html_log(name: str, blocks: list[HtmlBlock], seconds: float) -> str:
    """print용 로그. 첫 줄 요약, 이후 블록 하나에 한 줄."""
    head = f"== {name}: 블록 {len(blocks)}개, {seconds:.2f}초"
    rows = [f"{i:3d}  {b.tag:<8}  {b.text.replace(chr(10), ' ⏎ ')}" for i, b in enumerate(blocks)]
    return "\n".join([head, *rows]) + "\n"


def read_html(html: str | bytes, name: str = "page.html") -> tuple[list[HtmlBlock], str, float]:
    """추출 + 로그 한 번에. (blocks, log, seconds)"""
    start = time.perf_counter()
    blocks = extract_html(html)
    seconds = time.perf_counter() - start
    return blocks, format_html_log(name, blocks, seconds), seconds
