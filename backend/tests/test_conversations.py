from app.config import settings


def new_conversation(client):
    return client.post("/api/conversations", json={"title": "Test"}).json()["id"]


def test_health_and_cors(client):
    response = client.get("/api/health", headers={"Origin": "http://127.0.0.1:5173"})
    assert response.json() == {"status": "ok", "provider": "mock"}
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"


def test_send_message_returns_and_stores_both_messages(client):
    cid = new_conversation(client)
    for text in ("First", "Second"):
        body = client.post(f"/api/conversations/{cid}/messages", json={"content": f" {text} "}).json()
        assert body["user_message"]["content"] == text
        assert body["user_message"]["role"] == "user"
        assert text in body["assistant_message"]["content"]
    stored = client.get(f"/api/conversations/{cid}").json()["messages"]
    assert [m["role"] for m in stored] == ["user", "assistant", "user", "assistant"]


def test_invalid_requests(client):
    cid = new_conversation(client)
    assert client.post(f"/api/conversations/{cid}/messages", json={"content": "  "}).status_code == 400
    assert client.post("/api/conversations/999/messages", json={"content": "Hi"}).status_code == 404
    assert client.get("/api/conversations/999").status_code == 404


def test_failed_ai_request_stores_nothing(client, monkeypatch):
    cid = new_conversation(client)
    monkeypatch.setattr(settings, "ai_provider", "anthropic")
    response = client.post(f"/api/conversations/{cid}/messages", json={"content": "Hi"})
    assert response.status_code == 502
    assert "ANTHROPIC_API_KEY" in response.json()["detail"]
    assert client.get(f"/api/conversations/{cid}").json()["messages"] == []


def test_only_recent_messages_are_sent_to_the_ai(client, monkeypatch):
    seen = []

    class RecordingProvider:
        async def reply(self, system, messages):
            seen.append([m["content"] for m in messages])
            return "Answer"

    monkeypatch.setattr("app.main.get_provider", RecordingProvider)
    monkeypatch.setattr(settings, "ai_context_messages", 3)
    cid = new_conversation(client)
    for text in ("One", "Two", "Three"):
        client.post(f"/api/conversations/{cid}/messages", json={"content": text})
    # The limit of 3 would start with an answer, so that one is dropped as well.
    assert seen[-1] == ["Two", "Answer", "Three"]
    assert len(client.get(f"/api/conversations/{cid}").json()["messages"]) == 6
