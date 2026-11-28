from pathlib import Path

from fastapi.testclient import TestClient

from tests.conftest import upload


def _titles(book: dict) -> list[str]:  # type: ignore[type-arg]
    return [s["title"] for s in book["sections"]]


def test_upload_returns_toc_and_dedupes(client: TestClient, fixture_files: dict[str, Path]) -> None:
    res = upload(client, fixture_files["epub"])
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["created"] is True
    book = body["book"]
    assert book["title"] == "Notes on Data Systems"
    assert _titles(book)[:3] == ["Preface", "Replication", "Leaders and Followers"]
    leaders = book["sections"][2]
    assert leaders["parent_id"] == book["sections"][1]["id"]
    assert leaders["chunk_count"] == 1 and leaders["token_count"] > 100
    again = upload(client, fixture_files["epub"]).json()
    assert again["created"] is False and again["book"]["id"] == book["id"]
    assert len(client.get("/api/books").json()) == 1


def test_bad_files_get_a_clear_422(client: TestClient, fixture_files: dict[str, Path]) -> None:
    res = upload(client, fixture_files["scanned"])
    assert res.status_code == 422
    assert "OCR" in res.json()["detail"]


def test_rename_disable_merge_split(client: TestClient, fixture_files: dict[str, Path]) -> None:
    book = upload(client, fixture_files["pdf"]).json()["book"]
    sections = book["sections"]
    lag = next(s for s in sections if s["title"] == "Problems with Replication Lag")

    book = client.patch(f"/api/sections/{lag['id']}", json={"title": "Replication lag"}).json()
    assert "Replication lag" in _titles(book)
    book = client.patch(f"/api/sections/{lag['id']}", json={"enabled": False}).json()
    assert next(s for s in book["sections"] if s["id"] == lag["id"])["enabled"] is False

    outages = next(s for s in book["sections"] if s["title"] == "Handling Node Outages")
    book = client.patch(f"/api/sections/{outages['id']}", json={"action": "merge_next"}).json()
    assert "Replication lag" not in _titles(book)
    merged = client.get(f"/api/sections/{outages['id']}").json()
    assert "Asynchronous followers apply changes" in merged["text"]
    assert [s["position"] for s in book["sections"]] == list(range(len(book["sections"])))

    split_at = merged["text"].index("Problems with Replication Lag")  # renames keep the text
    book = client.patch(
        f"/api/sections/{outages['id']}",
        json={"action": "split", "split_at": split_at, "split_title": "Lag again"},
    ).json()
    titles = _titles(book)
    assert titles.index("Lag again") == titles.index("Handling Node Outages") + 1
    first = client.get(f"/api/sections/{outages['id']}").json()
    assert "Asynchronous followers" not in first["text"]
    assert first["chunk_count"] == 1


def test_invalid_edits_are_409(client: TestClient, fixture_files: dict[str, Path]) -> None:
    book = upload(client, fixture_files["epub"]).json()["book"]
    last = book["sections"][-1]
    res = client.patch(f"/api/sections/{last['id']}", json={"action": "merge_next"})
    assert res.status_code == 409 and "last section" in res.json()["detail"]
    res = client.patch(f"/api/sections/{last['id']}", json={"action": "split", "split_at": 99999})
    assert res.status_code == 409


def test_delete_book_removes_file(client: TestClient, fixture_files: dict[str, Path], app) -> None:  # type: ignore[no-untyped-def]
    book = upload(client, fixture_files["epub"]).json()["book"]
    files = list(app.state.bookdrill.books_dir.iterdir())
    assert len(files) == 1
    assert client.delete(f"/api/books/{book['id']}").status_code == 204
    assert client.get(f"/api/books/{book['id']}").status_code == 404
    assert list(app.state.bookdrill.books_dir.iterdir()) == []
