import itertools
from pathlib import Path

import pytest

from bookdrill.core.parse import ParseError, parse_book
from bookdrill.core.parse.text import html_to_text

EXPECTED = [
    (0, "Preface", False),
    (0, "Replication", True),
    (1, "Leaders and Followers", True),
    (1, "Handling Node Outages", True),
    (1, "Problems with Replication Lag", True),
    (0, "Partitioning", True),
    (1, "Partitioning of Key-Value Data", True),
    (1, "Rebalancing Partitions", True),
    (0, "Index", False),
]


@pytest.mark.parametrize("kind", ["epub", "pdf", "pdf_no_outline"])
def test_toc_detected(fixture_files: dict[str, Path], kind: str) -> None:
    book = parse_book(fixture_files[kind])
    assert book.title == "Notes on Data Systems"
    assert book.author == "Test Author"
    assert [(s.level, s.title, s.enabled) for s in book.sections] == EXPECTED


@pytest.mark.parametrize("kind", ["epub", "pdf", "pdf_no_outline"])
def test_section_spans_start_at_their_heading(fixture_files: dict[str, Path], kind: str) -> None:
    book = parse_book(fixture_files[kind])
    for s in book.sections:
        assert book.section_text(s).startswith(s.title)
    spans = [(s.char_start, s.char_end) for s in book.sections]
    assert all(a[1] == b[0] for a, b in itertools.pairwise(spans))
    assert spans[-1][1] == len(book.text)


def test_pdf_drops_running_header_and_page_numbers(fixture_files: dict[str, Path]) -> None:
    book = parse_book(fixture_files["pdf"])
    replication = next(s for s in book.sections if s.title == "Leaders and Followers")
    text = book.section_text(replication)
    assert "Notes on Data Systems" not in book.text
    assert "\n\n2\n\n" not in book.text
    # A paragraph is re-flowed onto one line.
    assert "The leader appends the write to its log and ships the log" in text
    assert replication.ref == "p2"


def test_epub_refs_point_at_anchors(fixture_files: dict[str, Path]) -> None:
    book = parse_book(fixture_files["epub"])
    refs = {s.title: s.ref for s in book.sections}
    assert refs["Handling Node Outages"] == "ch1.xhtml#s1"


def test_scanned_pdf_is_refused(fixture_files: dict[str, Path]) -> None:
    with pytest.raises(ParseError, match="no text layer"):
        parse_book(fixture_files["scanned"])


def test_unsupported_type(tmp_path: Path) -> None:
    path = tmp_path / "book.mobi"
    path.write_text("x")
    with pytest.raises(ParseError, match="PDF or an EPUB"):
        parse_book(path)


def test_html_to_text_keeps_paragraphs_and_anchor_offsets() -> None:
    html = (
        "<html><body><h1>Title</h1><p>One <b>bold</b>\n  word.</p>"
        "<p id='a'>Two</p><script>x()</script><ul><li>Item</li></ul></body></html>"
    )
    text, anchors, headings = html_to_text(html)
    assert text == "Title\n\nOne bold word.\n\nTwo\n\nItem"
    assert text[anchors["a"] :].startswith("Two")
    assert headings == [(0, "h1", "Title")]
