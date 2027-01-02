import os
import tempfile
from pathlib import Path

# Must be set before the app is imported: tests never touch the real database or .env values.
_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["DATABASE_PATH"] = str(Path(_tmp.name) / "data" / "database" / "language_coach.db")
os.environ["AI_PROVIDER"] = "mock"
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["ANKI_AUTO_SYNC"] = "false"

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def use_provider(monkeypatch):
    def install(provider):
        monkeypatch.setattr("app.main.get_provider", lambda: provider)
        monkeypatch.setattr("app.ai.factory.get_provider", lambda: provider)
        return provider
    return install


@pytest.fixture
def send(client):
    """Send a message in a new conversation and return the stored user message."""
    def send_message(content):
        cid = client.post("/api/conversations", json={"title": "Test"}).json()["id"]
        response = client.post(f"/api/conversations/{cid}/messages", json={"content": content})
        return cid, response.json()["user_message"]
    return send_message
