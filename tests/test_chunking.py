import itertools

from bookdrill.config import ChunkingConfig
from bookdrill.core.chunking import chunk_text, estimate_tokens
from tests.fixtures.books import long_paragraphs

CFG = ChunkingConfig()


def test_short_section_is_one_chunk() -> None:
    text = "\n\n".join(long_paragraphs(5))
    chunks = chunk_text(text, CFG, 4.0)
    assert len(chunks) == 1
    assert chunks[0].text == text
    assert (chunks[0].char_start, chunks[0].char_end) == (0, len(text))


def test_long_section_respects_bounds_offsets_and_overlap() -> None:
    text = "\n\n".join(long_paragraphs(120))
    chunks = chunk_text(text, CFG, 4.0)
    assert len(chunks) > 3
    for c in chunks:
        assert c.token_count <= CFG.max_tokens
        assert c.token_count >= CFG.min_tokens
        assert text[c.char_start : c.char_end] == c.text
    for a, b in itertools.pairwise(chunks):
        overlap = (a.char_end - b.char_start) / (b.char_end - b.char_start)
        assert 0.03 < overlap <= CFG.overlap + 0.02
    # Together the chunks cover the whole text.
    assert chunks[0].char_start == 0 and chunks[-1].char_end == len(text)


def test_prefers_breaking_before_a_subheading() -> None:
    first = "\n\n".join(long_paragraphs(20))
    second = "\n\n".join(long_paragraphs(20))
    text = f"{first}\n\nHot Spots and Skew\n\n{second}"
    chunks = chunk_text(text, CFG, 4.0)
    assert len(chunks) == 2
    assert "Hot Spots and Skew" not in chunks[0].text
    assert chunks[0].char_end == text.index("Hot Spots and Skew") - 2


def test_one_huge_paragraph_is_split_on_sentences() -> None:
    text = " ".join(long_paragraphs(80))  # no paragraph breaks at all
    chunks = chunk_text(text, CFG, 4.0)
    assert len(chunks) > 1
    assert all(c.token_count <= CFG.max_tokens for c in chunks)


def test_hash_is_stable() -> None:
    a = chunk_text("Same text here.", CFG, 4.0)[0]
    b = chunk_text("Same text here.", CFG, 4.0)[0]
    assert a.chunk_hash == b.chunk_hash
    assert estimate_tokens("abcd" * 10, 4.0) == 10
