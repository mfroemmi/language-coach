import pytest

from app.config import settings
from app.models import DEFAULT_TITLE


class TitleProvider:
    def __init__(self, title, before_answer=lambda: None):
        self.title, self.before_answer, self.calls = title, before_answer, 0

    async def reply(self, system, messages):
        return "Answer"

    async def structured(self, system, messages, output):
        self.calls += 1
        self.before_answer()
        return output(title=self.title)


@pytest.fixture
def start(client):
    def start_conversation(text="I like hiking in the Alps"):
        cid = client.post("/api/conversations", json={}).json()["id"]
        client.post(f"/api/conversations/{cid}/messages", json={"content": text})
        return cid
    return start_conversation


def ensure(client, cid):
    return client.post(f"/api/conversations/{cid}/title")


def test_title_is_generated_once(client, start, use_provider):
    provider = use_provider(TitleProvider(' "Hiking in the Alps." '))
    cid = start()
    for _ in range(2):
        assert ensure(client, cid).json()["title"] == "Hiking in the Alps"
    assert provider.calls == 1
    assert client.get("/api/conversations").json()[0]["title"] == "Hiking in the Alps"


def test_first_message_is_used_without_a_generated_title(client, start):
    title = ensure(client, start("word " * 40)).json()["title"]  # The mock provider returns no title.
    assert title.startswith("word word") and title.endswith("word…") and len(title) <= 60


def test_empty_conversation_keeps_default(client, use_provider):
    provider = use_provider(TitleProvider("X"))
    cid = client.post("/api/conversations", json={}).json()["id"]
    assert ensure(client, cid).json()["title"] == DEFAULT_TITLE
    assert provider.calls == 0
    assert ensure(client, 999).status_code == 404


def test_rename(client, start, use_provider):
    provider = use_provider(TitleProvider("Generated"))
    cid = start()
    before = client.get(f"/api/conversations/{cid}").json()["updated_at"]
    body = client.patch(f"/api/conversations/{cid}", json={"title": "  My title "}).json()
    assert (body["title"], body["updated_at"]) == ("My title", before)
    assert ensure(client, cid).json()["title"] == "My title"
    assert provider.calls == 0
    assert client.patch(f"/api/conversations/{cid}", json={"title": "  "}).status_code == 422
    assert client.patch("/api/conversations/999", json={"title": "x"}).status_code == 404


def test_rename_while_waiting_wins(client, start, use_provider):
    cid = start()
    from app.database import SessionLocal
    from app.models import Conversation

    def rename():
        with SessionLocal() as db:
            db.get(Conversation, cid).title = "Mine"
            db.commit()

    use_provider(TitleProvider("Generated", rename))
    assert ensure(client, cid).json()["title"] == "Mine"


def test_failure_keeps_default_for_a_later_attempt(client, start, monkeypatch):
    cid = start()
    monkeypatch.setattr(settings, "ai_provider", "anthropic")
    assert ensure(client, cid).status_code == 502
    assert client.get(f"/api/conversations/{cid}").json()["title"] == DEFAULT_TITLE
