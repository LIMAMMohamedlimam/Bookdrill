from pathlib import Path

import pytest

from bookdrill.cli import main

REPO = Path(__file__).parent.parent


def test_ingest_prints_toc(
    fixture_files: dict[str, Path],
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("BOOKDRILL_CONFIG", str(REPO / "config.example.yaml"))
    assert main(["ingest", str(fixture_files["epub"])]) == 0
    out = capsys.readouterr().out
    assert "Notes on Data Systems" in out
    assert "    Leaders and Followers" in out
    assert "- Index" in out
