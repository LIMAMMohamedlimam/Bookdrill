"""Build small test books (EPUB and PDF) from self-written text.

No copyrighted text: everything here was written for these tests.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pymupdf
from ebooklib import epub


@dataclass
class FixtureSection:
    title: str
    paragraphs: list[str]
    children: list[FixtureSection] = field(default_factory=list)


LEADER = [
    "A leader-based system sends every write to one node, the leader. The leader appends the "
    "write to its log and ships the log to its followers, which apply the same changes in the "
    "same order. Reads can go to any node, which spreads load but means a follower may lag.",
    "Replication can be synchronous or asynchronous. A synchronous follower confirms each write "
    "before the leader reports success, so the data survives a leader crash, but one slow "
    "follower stalls every write. Most systems make one follower synchronous and the rest "
    "asynchronous, a setup sometimes called semi-synchronous.",
]
FAILOVER = [
    "When the leader fails, a follower must be promoted. Detecting the failure usually relies "
    "on a timeout: too short and a busy leader is replaced for no reason, too long and writes "
    "are unavailable while the system waits.",
    "Failover can lose data. If the old leader had writes that no follower received, the new "
    "leader never sees them, and when the old leader returns those writes conflict with the "
    "new history. Many systems simply discard them, which surprises clients that saw success.",
]
LAG = [
    "Asynchronous followers apply changes after a delay called replication lag. Under normal "
    "load the lag is a fraction of a second, but during a spike or a network problem it can "
    "grow to minutes, and a read from a lagging follower returns stale data.",
    "Read-your-writes consistency promises that a user always sees their own updates. One way "
    "to provide it is to read anything the user may have modified from the leader, or to "
    "remember the time of the user's last write and avoid followers that are behind it.",
]
PARTITION = [
    "Partitioning splits a large dataset so that each record belongs to exactly one partition. "
    "Each node can then own a share of the data and of the queries, which lets a system scale "
    "beyond one machine.",
    "Partitioning by key range keeps neighbouring keys together, which makes range scans cheap, "
    "but a range that receives most writes, such as today's timestamps, becomes a hot spot. "
    "Partitioning by a hash of the key spreads writes evenly but loses efficient range queries.",
]
REBALANCE = [
    "Over time partitions move between nodes: a node joins, another fails, or the data grows. "
    "Rebalancing should move as little data as possible and keep the system available while "
    "it runs.",
    "A common approach creates many more partitions than nodes, for example a thousand "
    "partitions on ten nodes, and moves whole partitions. Hashing a key modulo the number of "
    "nodes is a poor choice, because adding one node moves almost every key.",
]


def sample_book() -> list[FixtureSection]:
    return [
        FixtureSection("Preface", ["This short book was written to test a parser."]),
        FixtureSection(
            "Replication",
            ["This chapter explains how copies of the same data are kept on several machines."],
            [
                FixtureSection("Leaders and Followers", LEADER),
                FixtureSection("Handling Node Outages", FAILOVER),
                FixtureSection("Problems with Replication Lag", LAG),
            ],
        ),
        FixtureSection(
            "Partitioning",
            ["This chapter explains how a large dataset is split across machines."],
            [
                FixtureSection("Partitioning of Key-Value Data", PARTITION),
                FixtureSection("Rebalancing Partitions", REBALANCE),
            ],
        ),
        FixtureSection("Index", ["leader, 3", "partition, 7", "replication lag, 5"]),
    ]


def long_paragraphs(count: int, words: int = 120) -> list[str]:
    """Deterministic filler paragraphs for chunking tests."""
    base = (LEADER + FAILOVER + LAG + PARTITION + REBALANCE) * 10
    out = []
    for i in range(count):
        text = base[i % len(base)].split()
        out.append(f"Point {i + 1}. " + " ".join((text * 4)[:words]) + ".")
    return out


def _flatten(sections: list[FixtureSection], level: int = 0):  # type: ignore[no-untyped-def]
    for s in sections:
        yield level, s
        yield from _flatten(s.children, level + 1)


def build_epub(path: Path, sections: list[FixtureSection] | None = None) -> Path:
    sections = sections or sample_book()
    book = epub.EpubBook()
    book.set_identifier("bookdrill-test-1")
    book.set_title("Notes on Data Systems")
    book.set_language("en")
    book.add_author("Test Author")

    chapters = []
    toc: list = []  # type: ignore[type-arg]
    for ci, chapter in enumerate(sections):
        fname = f"ch{ci}.xhtml"
        body = [f"<h1>{chapter.title}</h1>"] + [f"<p>{p}</p>" for p in chapter.paragraphs]
        links = []
        for si, sec in enumerate(chapter.children):
            anchor = f"s{si}"
            body.append(f'<h2 id="{anchor}">{sec.title}</h2>')
            body += [f"<p>{p}</p>" for p in sec.paragraphs]
            links.append(epub.Link(f"{fname}#{anchor}", sec.title, f"c{ci}s{si}"))
        item = epub.EpubHtml(title=chapter.title, file_name=fname, lang="en")
        item.content = "<html><body>" + "".join(body) + "</body></html>"
        book.add_item(item)
        chapters.append(item)
        link = epub.Link(fname, chapter.title, f"c{ci}")
        toc.append((epub.Section(chapter.title, href=fname), links) if links else link)
    book.toc = toc
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = ["nav", *chapters]
    epub.write_epub(str(path), book)
    return path


def build_pdf(
    path: Path, sections: list[FixtureSection] | None = None, *, outline: bool = True
) -> Path:
    """A text-layer PDF: 20pt chapter titles, 14pt bold section titles, 10pt body,
    a running header and page numbers to strip."""
    sections = sections or sample_book()
    doc = pymupdf.open()
    toc: list[list[object]] = []
    width, height, margin = 420, 595, 50
    page = None
    y = 0.0

    def new_page() -> None:
        nonlocal page, y
        page = doc.new_page(width=width, height=height)
        page.insert_text((margin, 30), "Notes on Data Systems", fontsize=8)
        page.insert_text((width / 2, height - 25), str(len(doc)), fontsize=8)
        y = 70

    def write(text: str, size: float, font: str = "helv", gap: float = 6) -> None:
        nonlocal y
        assert page is not None
        rect = pymupdf.Rect(margin, y, width - margin, height - 50)
        lines = max(1, int(len(text) * size * 0.5 / (width - 2 * margin)) + 1)
        needed = lines * size * 1.4 + gap
        if y + needed > height - 50:
            new_page()
            rect = pymupdf.Rect(margin, y, width - margin, height - 50)
        page.insert_textbox(rect, text, fontsize=size, fontname=font)
        y += needed

    for level, sec in _flatten(sections):
        if level == 0:
            new_page()
            write(sec.title, 20, "hebo", 12)
        else:
            write(sec.title, 14, "hebo", 8)
        toc.append([level + 1, sec.title, len(doc)])
        for p in sec.paragraphs:
            write(p, 10)
    if outline:
        doc.set_toc(toc)
    doc.set_metadata({"title": "Notes on Data Systems", "author": "Test Author"})
    doc.save(str(path))
    return path


def build_scanned_pdf(path: Path) -> Path:
    doc = pymupdf.open()
    page = doc.new_page()
    page.draw_rect(pymupdf.Rect(50, 50, 300, 300), fill=(0.5, 0.5, 0.5))
    doc.save(str(path))
    return path
