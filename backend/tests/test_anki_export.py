import io
import sqlite3
import zipfile

WORD = {"english": "train station", "german": "Bahnhof", "description": "Where trains stop.",
        "example": "It is near.", "word_type": "noun"}


def export(client, tmp_path):
    """Return the exported notes as {guid: fields} and the number of cards."""
    response = client.get("/api/vocabulary/anki")
    assert response.status_code == 200
    assert 'filename="language-coach.apkg"' in response.headers["content-disposition"]
    path = tmp_path / "collection.anki2"
    path.write_bytes(zipfile.ZipFile(io.BytesIO(response.content)).read("collection.anki2"))
    db = sqlite3.connect(path)
    try:
        notes = {guid: fields.split("\x1f") for guid, fields in db.execute("SELECT guid, flds FROM notes")}
        return notes, db.execute("SELECT COUNT(*) FROM cards").fetchone()[0]
    finally:
        db.close()


def test_every_word_has_a_card_for_each_direction(client, tmp_path):
    client.post("/api/vocabulary", json=WORD)
    client.post("/api/vocabulary", json=WORD | {"english": "R&D <b>", "german": "Größe", "description": "", "example": ""})
    notes, cards = export(client, tmp_path)
    assert cards == 4
    assert list(notes.values()) == [["train station", "Bahnhof", "noun", "Where trains stop.", "It is near."],
                                    ["R&amp;D &lt;b&gt;", "Größe", "noun", "", ""]]


def test_edited_word_stays_the_same_note(client, tmp_path):
    word = client.post("/api/vocabulary", json=WORD).json()
    before, _ = export(client, tmp_path)
    client.put(f"/api/vocabulary/{word['id']}", json=WORD | {"english": "railway station"})
    after, _ = export(client, tmp_path)
    assert before.keys() == after.keys()
    assert next(iter(after.values()))[0] == "railway station"


def test_new_word_with_reused_id_is_a_new_note(client, tmp_path):
    word = client.post("/api/vocabulary", json=WORD).json()
    before, _ = export(client, tmp_path)
    client.delete(f"/api/vocabulary/{word['id']}")
    other = client.post("/api/vocabulary", json=WORD | {"english": "tree", "german": "Baum"}).json()
    assert other["id"] == word["id"]
    after, _ = export(client, tmp_path)
    assert before.keys().isdisjoint(after.keys())


def test_empty_vocabulary_is_not_exported(client):
    response = client.get("/api/vocabulary/anki")
    assert (response.status_code, response.json()["detail"]) == (404, "There are no words to export yet.")
