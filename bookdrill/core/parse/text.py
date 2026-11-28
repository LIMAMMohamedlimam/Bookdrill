"""HTML → plain text with paragraph breaks and anchor offsets."""

from __future__ import annotations

import re
import warnings

from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
from bs4.element import Comment, NavigableString, Tag

BLOCK_TAGS = {
    "p", "div", "section", "article", "header", "footer", "aside", "blockquote", "pre",
    "h1", "h2", "h3", "h4", "h5", "h6", "li", "ul", "ol", "table", "tr", "figure",
    "figcaption", "dt", "dd", "dl", "br", "hr",
}  # fmt: skip
SKIP_TAGS = {"script", "style", "head", "title", "svg", "math", "nav"}
_WS = re.compile(r"\s+")


class TextBuilder:
    """Appends text with collapsed spaces and normalized paragraph breaks.

    Offsets (self.length) stay valid because nothing is ever rewritten.
    """

    def __init__(self) -> None:
        self.parts: list[str] = []
        self.length = 0
        self._tail = ""
        self._pending_space = False

    def _emit(self, s: str) -> None:
        self.parts.append(s)
        self.length += len(s)
        self._tail = (self._tail + s)[-2:]

    def text(self, s: str) -> None:
        s = _WS.sub(" ", s)
        core = s.strip()
        if not core:
            self._pending_space = self._pending_space or bool(s)
            return
        if (self._pending_space or s[0] == " ") and self._tail and not self._tail[-1].isspace():
            self._emit(" ")
        self._emit(core)
        self._pending_space = s[-1] == " "

    def paragraph_break(self) -> None:
        self._pending_space = False
        if self.length == 0 or self._tail == "\n\n":
            return
        self._emit("\n" if self._tail.endswith("\n") else "\n\n")

    def value(self) -> str:
        return "".join(self.parts)


def html_to_text(html: bytes | str) -> tuple[str, dict[str, int], list[tuple[int, str, str]]]:
    """Returns (text, anchor id → offset, headings as (offset, tag, text))."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", XMLParsedAsHTMLWarning)
        soup = BeautifulSoup(html, "lxml")
    root = soup.body or soup
    out = TextBuilder()
    anchors: dict[str, int] = {}
    headings: list[tuple[int, str, str]] = []

    def walk(node: Tag) -> None:
        for child in node.children:
            if isinstance(child, Comment):
                continue
            if isinstance(child, NavigableString):
                out.text(str(child))
                continue
            if not isinstance(child, Tag) or child.name in SKIP_TAGS:
                continue
            block = child.name in BLOCK_TAGS
            if block:
                out.paragraph_break()
            for key in ("id", "name"):
                value = child.get(key)
                if isinstance(value, str) and value not in anchors:
                    anchors[value] = out.length
            if child.name in {"h1", "h2", "h3", "h4", "h5", "h6"}:
                headings.append((out.length, child.name, child.get_text(" ", strip=True)))
            walk(child)
            if block:
                out.paragraph_break()

    walk(root)
    return out.value().rstrip(), anchors, headings
