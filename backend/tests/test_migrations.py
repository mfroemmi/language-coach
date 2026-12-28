import sqlite3
from contextlib import closing

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from app.backup import DB_MEMBER
from app.database import Base
from app.migrate import upgrade_database
from tests.fakes import FakeProvider
from tests.test_backup import make_database, make_zip, titles, upload
from tests.test_corrections import ANALYSIS, TEXT

# Schema of the first version, created without migrations.
OLD_DATABASE = """
CREATE TABLE conversations (id INTEGER NOT NULL, title VARCHAR(200) NOT NULL, created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL, PRIMARY KEY (id));
CREATE INDEX ix_conversations_id ON conversations (id);
CREATE TABLE messages (id INTEGER NOT NULL, conversation_id INTEGER NOT NULL, role VARCHAR(20) NOT NULL,
    content TEXT NOT NULL, created_at DATETIME NOT NULL, PRIMARY KEY (id),
    FOREIGN KEY(conversation_id) REFERENCES conversations (id));
CREATE INDEX ix_messages_conversation_id ON messages (conversation_id);
CREATE INDEX ix_messages_id ON messages (id);
INSERT INTO conversations VALUES (1, 'Old', '2026-01-01 00:00:00', '2026-01-01 00:00:00');
INSERT INTO messages VALUES (1, 1, 'user', 'Hello', '2026-01-01 00:00:00');
"""


def schema_differences(path):
    engine = create_engine(f"sqlite:///{path.as_posix()}", poolclass=NullPool)
    with engine.connect() as connection:
        return compare_metadata(MigrationContext.configure(connection), Base.metadata)


def test_new_and_old_databases_match_the_models(tmp_path):
    new, old, backups = tmp_path / "new.db", tmp_path / "old.db", tmp_path / "backups"
    make_database(old, OLD_DATABASE)
    for path in (new, old):
        upgrade_database(path, backups)
        assert schema_differences(path) == []
        upgrade_database(path, backups)
    # Only the database that already had data is saved, and only once.
    assert len(list(backups.glob("before-update-*.zip"))) == 1
    with closing(sqlite3.connect(old)) as con:
        assert con.execute("SELECT content FROM messages").fetchall() == [("Hello",)]


def test_old_backup_can_be_imported_and_used(client, tmp_path):
    response = upload(client, make_zip({DB_MEMBER: make_database(tmp_path / "old.db", OLD_DATABASE)}))
    assert response.status_code == 200, response.text
    assert titles(client) == ["Old"]
    assert client.post("/api/messages/1/correction").status_code == 200


def test_backup_contains_corrections_and_vocabulary(client, send, use_provider):
    use_provider(FakeProvider(**ANALYSIS))
    _, message = send(TEXT)
    client.post(f"/api/messages/{message['id']}/correction")
    before = client.get("/api/corrections").json(), client.get("/api/vocabulary").json()
    backup = client.get("/api/project/export").content
    client.delete(f"/api/vocabulary/{before[1][0]['id']}")
    assert upload(client, backup).status_code == 200
    assert (client.get("/api/corrections").json(), client.get("/api/vocabulary").json()) == before


def test_unusable_schemas_are_rejected(client, tmp_path):
    client.post("/api/conversations", json={"title": "Keep me"})
    version = "CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL);"
    cases = {
        "newer": OLD_DATABASE + version + "INSERT INTO alembic_version VALUES ('9999');",
        "incomplete": OLD_DATABASE + version + "INSERT INTO alembic_version VALUES ('0002');",
        "conflict": OLD_DATABASE + "CREATE TABLE vocabulary (x);",
    }
    for name, script in cases.items():
        response = upload(client, make_zip({DB_MEMBER: make_database(tmp_path / f"{name}.db", script)}))
        assert response.status_code == 400, f"{name}: {response.text}"
        assert titles(client) == ["Keep me"], name
