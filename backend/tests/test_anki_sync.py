import json
import sqlite3
import zipfile

import httpx
import pytest

from app.database import SessionLocal
from app.main import app
from app.services.anki_sync import NOT_RUNNING, AnkiError, AnkiSync

WORD = {"english": "tree", "german": "Baum", "description": "", "example": "", "word_type": "noun"}


class FakeAnki:
    """Answers like AnkiConnect and remembers the words it received."""
    def __init__(self, tmp_path):
        self.tmp_path, self.imports, self.actions, self.errors, self.running = tmp_path, [], [], {}, True
        self.sync = self.connect()

    def connect(self):
        client = httpx.Client(transport=httpx.MockTransport(self.answer))
        return AnkiSync("http://anki.test", self.tmp_path / "anki", client)

    def answer(self, request):
        if not self.running:
            raise httpx.ConnectError("refused")
        body = json.loads(request.content)
        self.actions.append(body["action"])
        if error := self.errors.get(body["action"]):
            return httpx.Response(200, json={"result": None, "error": error})
        if body["action"] == "importPackage":
            path = self.tmp_path / "read.anki2"
            path.write_bytes(zipfile.ZipFile(body["params"]["path"]).read("collection.anki2"))
            db = sqlite3.connect(path)
            self.imports.append([row[0].split("\x1f")[0] for row in db.execute("SELECT flds FROM notes")])
            db.close()
        return httpx.Response(200, json={"result": True, "error": None})

    def transfer(self):
        with SessionLocal() as db:
            return self.sync.transfer(db)


@pytest.fixture
def anki(client, tmp_path):
    return FakeAnki(tmp_path)


def test_only_new_and_changed_words_are_sent(client, anki):
    assert anki.transfer() == 0 and anki.actions == []
    word = client.post("/api/vocabulary", json=WORD).json()
    client.post("/api/vocabulary", json=WORD | {"english": "house", "german": "Haus"})
    assert anki.transfer() == 2
    assert anki.actions == ["version", "importPackage", "sync"]
    client.post(f"/api/vocabulary/{word['id']}/review", json={"rating": "good"})
    assert anki.transfer() == 0
    client.put(f"/api/vocabulary/{word['id']}", json=WORD | {"english": "a tree"})
    anki.sync = anki.connect()  # A restart must not send everything again.
    assert anki.transfer() == 1
    assert anki.imports == [["tree", "house"], ["a tree"]]


def test_words_wait_until_anki_is_open(client, anki):
    client.post("/api/vocabulary", json=WORD)
    anki.running = False
    with pytest.raises(AnkiError):
        anki.transfer()
    assert anki.sync.problem == NOT_RUNNING
    anki.running = True
    assert anki.transfer() == 1
    assert anki.sync.problem == ""


def test_failed_import_is_repeated_but_failed_sync_is_not(client, anki):
    client.post("/api/vocabulary", json=WORD)
    anki.errors = {"importPackage": "collection is not available"}
    with pytest.raises(AnkiError, match="not available"):
        anki.transfer()
    anki.errors = {"sync": "not logged in"}
    assert anki.transfer() == 1
    assert "sync with AnkiWeb failed: not logged in" in anki.sync.problem
    assert anki.transfer() == 0
    assert anki.actions.count("sync") == 1


def test_status(client, anki, monkeypatch):
    url = "/api/vocabulary/anki/status"
    assert client.get(url).json() == {"enabled": False, "pending": 0, "problem": ""}
    monkeypatch.setattr(app.state, "anki", anki.sync)
    client.post("/api/vocabulary", json=WORD)
    assert client.get(url).json()["pending"] == 1
    anki.transfer()
    assert client.get(url).json() == {"enabled": True, "pending": 0, "problem": ""}
