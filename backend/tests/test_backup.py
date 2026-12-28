import io
import sqlite3
from contextlib import closing
from zipfile import ZIP_DEFLATED, ZipFile

from app.backup import DB_MEMBER
from app.config import settings


def make_zip(members):
    buffer = io.BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def make_database(path, script):
    with closing(sqlite3.connect(path)) as con:
        con.executescript(script)
    return path.read_bytes()


def upload(client, content, name="backup.zip"):
    return client.post("/api/project/import", files={"file": (name, content)})


def titles(client):
    return [c["title"] for c in client.get("/api/conversations").json()]


def database_from(zip_bytes):
    with ZipFile(io.BytesIO(zip_bytes)) as archive:
        return archive.read(DB_MEMBER)


def test_export_contains_only_database_and_info(client):
    response = client.get("/api/project/export")
    assert response.status_code == 200
    with ZipFile(io.BytesIO(response.content)) as archive:
        assert sorted(archive.namelist()) == ["backup-info.json", DB_MEMBER]


def test_round_trip_while_connections_are_open(client):
    cid = client.post("/api/conversations", json={"title": "Old"}).json()["id"]
    client.post(f"/api/conversations/{cid}/messages", json={"content": "Grüße from me"})
    backup = client.get("/api/project/export").content
    client.post("/api/conversations", json={"title": "New"})

    with closing(sqlite3.connect(settings.resolved_database_path)) as other:
        other.execute("SELECT * FROM conversations").fetchall()
        response = upload(client, backup)
    assert response.status_code == 200, response.text
    assert titles(client) == ["Old"]
    assert client.get(f"/api/conversations/{cid}").json()["messages"][0]["content"] == "Grüße from me"

    # The automatic safety backup restores the state from before the import.
    name = response.json()["message"].split("data/backups/")[1].rstrip(".")
    safety = (settings.data_dir / "backups" / name).with_suffix(".zip").read_bytes()
    assert upload(client, safety).status_code == 200
    assert sorted(titles(client)) == ["New", "Old"]
    # The app can still write afterwards.
    assert client.post("/api/conversations", json={"title": "After"}).status_code == 200


def bad_uploads(client, tmp_path):
    good = client.get("/api/project/export").content
    db = database_from(good)
    corrupt = bytearray(good)
    middle = len(good) // 3
    corrupt[middle:middle + 40] = b"\xff" * 40
    with_trigger = tmp_path / "trigger.db"
    with_trigger.write_bytes(db)
    make_database(with_trigger, "CREATE TRIGGER t AFTER INSERT ON messages BEGIN DELETE FROM conversations; END;")
    orphan = tmp_path / "orphan.db"
    orphan.write_bytes(db)
    make_database(orphan, "INSERT INTO messages VALUES (1, 999, 'user', 'x', '2026-01-01 00:00:00');")
    return {
        "not a zip": b"hello",
        "damaged zip": bytes(corrupt),
        "no database": make_zip({"readme.txt": "x"}),
        "garbage database": make_zip({DB_MEMBER: "garbage" * 500}),
        "empty database": make_zip({DB_MEMBER: b""}),
        "truncated database": make_zip({DB_MEMBER: db[: len(db) // 2]}),
        "foreign database": make_zip({DB_MEMBER: make_database(tmp_path / "f.db", "CREATE TABLE x(a);")}),
        "trigger": make_zip({DB_MEMBER: with_trigger.read_bytes()}),
        "orphan": make_zip({DB_MEMBER: orphan.read_bytes()}),
        "zip slip": make_zip({DB_MEMBER: db, "../../evil.txt": "x"}),
        "absolute path": make_zip({DB_MEMBER: db, "/evil.txt": "x"}),
        "drive path": make_zip({DB_MEMBER: db, "C:\\evil.txt": "x"}),
        "future format": make_zip({DB_MEMBER: db, "backup-info.json": '{"format_version": 99}'}),
        "bad info": make_zip({DB_MEMBER: db, "backup-info.json": "[]"}),
    }


def test_bad_uploads_are_rejected_and_keep_data(client, tmp_path):
    uploads = bad_uploads(client, tmp_path)
    client.post("/api/conversations", json={"title": "Keep me"})
    for case, content in uploads.items():
        response = upload(client, content)
        assert response.status_code == 400, f"{case}: {response.status_code} {response.text}"
        assert titles(client) == ["Keep me"], case


def test_wrong_file_extension(client):
    assert upload(client, b"x", "backup.txt").status_code == 400


def test_oversized_database_is_rejected(client, monkeypatch):
    backup = client.get("/api/project/export").content
    monkeypatch.setattr("app.backup.MAX_DATABASE_BYTES", 100)
    assert upload(client, backup).status_code == 400
