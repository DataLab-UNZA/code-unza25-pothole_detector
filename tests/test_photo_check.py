"""The photo check mode of the labelling service: only the five answers are accepted, a new answer replaces the old one, and others cannot see the photo."""
import importlib
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "labelling"))


@pytest.fixture
def client(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    monkeypatch.setenv("LABEL_DB", str(tmp_path / "l.sqlite"))
    monkeypatch.setenv("LABEL_IMAGES", str(tmp_path / "images"))
    monkeypatch.setenv("LABEL_COOKIE_PATH", "/")
    os.makedirs(tmp_path / "images" / "c")
    (tmp_path / "images" / "c" / "c-0001.webp").write_bytes(b"x")
    import app
    importlib.reload(app)
    with app.db() as c:
        for u, role in (("one", "annotator"), ("two", "annotator"), ("boss", "admin")):
            c.execute("INSERT INTO users(username, name, pw, role) VALUES(?,?,?,?)", (u, u, app.hash_pw("password"), role))
        c.execute("INSERT INTO items VALUES('c-0001','photo',10,'c/c-0001.webp',360,200,'[]','{}')")
        c.execute("INSERT INTO assignments VALUES('c-0001',1,1,0)")

    def signed_in(name):
        t = TestClient(app.app, base_url="https://testserver")
        assert t.post("/api/login", json={"username": name, "password": "password"}).status_code == 200
        return t
    return signed_in


def test_photo_check(client):
    t = client("one")
    assert [q["kind"] for q in t.get("/api/queue").json()] == ["photo"]
    assert t.get("/api/image/c-0001").headers["content-type"] == "image/webp"
    assert t.post("/api/item/c-0001", json={"fields": {"answer": "maybe"}}).status_code == 400
    assert t.post("/api/item/c-0001", json={}).status_code == 400
    for a in ("damage", "patch"):
        assert t.post("/api/item/c-0001", json={"fields": {"answer": a}, "seconds": 2}).status_code == 200
    assert t.get("/api/item/c-0001").json()["annotation"]["fields"] == {"answer": "patch"}
    assert client("two").get("/api/image/c-0001").status_code == 404
    out = [json.loads(x) for x in client("boss").get("/api/export").text.splitlines()]
    assert len(out) == 1 and out[0]["fields"]["answer"] == "patch"
