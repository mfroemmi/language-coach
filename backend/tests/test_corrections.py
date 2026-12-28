import pytest

from app.config import settings
from app.services.correction import unexplained_words
from tests.fakes import FakeProvider, make_analysis

TEXT = "Yesterday I go to the Bahnhof."
ANALYSIS = {
    "errors": [
        {"original": "go", "corrected": "went", "category": "tense", "explanation": "Vergangenheit.",
         "rule": "Use the past simple for finished actions."},
        {"original": "Yesterday", "corrected": "Yesterday", "category": "other", "explanation": "", "rule": ""},
    ],
    "corrected_text": "Yesterday I went to the train station.",
    "style_suggestions": [{"original": "Yesterday I", "suggestion": "Yesterday, I", "explanation": "Optional."}],
    "alternatives": ["I went to the station yesterday.", "Yesterday I went to the train station.", " "],
    "positives": ["Good word order."],
    "german_words": [
        {"original": "Bahnhof", "english": "train station", "word_type": "noun", "example": "The train station is old."},
        {"original": "Hotel", "english": "hotel", "word_type": "noun", "example": ""},
        {"original": "Schule", "english": "school", "word_type": "noun", "example": ""},
    ],
    "vocabulary": [
        {"english": "The train station", "german": "der Bahnhof", "example": "", "word_type": "noun",
         "source": "unknown_word"},
    ],
}


def correct(client, message):
    return client.post(f"/api/messages/{message['id']}/correction")


def test_correction_is_structured_and_stored(client, send, use_provider):
    provider = use_provider(FakeProvider(**ANALYSIS))
    cid, message = send(TEXT)
    response = correct(client, message)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["original_text"] == TEXT
    assert body["corrected_text"] == "Yesterday I went to the train station."
    # Dropped: errors without a change and German words that are not in the message.
    assert [(i["kind"], i["category"], i["corrected"]) for i in body["items"]] == [
        ("error", "german_word", "train station"), ("error", "tense", "went"), ("style", "style", "Yesterday, I")]
    assert body["alternatives"] == ["I went to the station yesterday."]
    assert [w["english"] for w in body["vocabulary"]] == ["train station"]

    # A repeated request returns the stored result without asking the AI again.
    count = len(provider.requests)
    assert correct(client, message).json() == body
    assert len(provider.requests) == count
    assert client.get(f"/api/conversations/{cid}").json()["messages"][0]["correction"] == body
    assert client.get("/api/corrections").json() == [body]


def test_text_without_errors_is_not_changed(client, send, use_provider):
    use_provider(FakeProvider(corrected_text="Hello, there!"))
    _, message = send("Hello there!")
    body = correct(client, message).json()
    assert body["corrected_text"] == "Hello there!"
    assert body["items"] == []


def test_only_the_previous_answer_is_sent_as_context(client, use_provider):
    provider = use_provider(FakeProvider())
    cid = client.post("/api/conversations", json={"title": "Test"}).json()["id"]
    client.post(f"/api/conversations/{cid}/messages", json={"content": "First"})
    second = client.post(f"/api/conversations/{cid}/messages", json={"content": "Second"}).json()["user_message"]
    correct(client, second)
    _, messages = provider.requests[-1]
    assert len(messages) == 1
    assert "Second" in messages[0]["content"] and "What did you do next?" in messages[0]["content"]
    assert "First" not in messages[0]["content"]


def test_invalid_messages(client, send):
    cid, _ = send("Hi")
    answer = client.get(f"/api/conversations/{cid}").json()["messages"][1]
    assert correct(client, answer).status_code == 400
    assert correct(client, {"id": 999}).status_code == 404


def test_failed_correction_can_be_repeated(client, send, monkeypatch):
    _, message = send("Hi")
    with monkeypatch.context() as patch:
        patch.setattr(settings, "ai_provider", "anthropic")
        assert correct(client, message).status_code == 502
    assert client.get("/api/corrections").json() == []
    assert correct(client, message).status_code == 200


@pytest.mark.parametrize("replacement", [None, "Other text"])
def test_message_replaced_while_waiting(client, send, use_provider, replacement):
    from sqlalchemy import text
    from app.database import engine

    class ReplacingProvider(FakeProvider):
        async def structured(self, *args):
            with engine.begin() as connection:
                if replacement:
                    connection.execute(text("UPDATE messages SET content = :c"), {"c": replacement})
                else:
                    connection.execute(text("DELETE FROM messages"))
            return self.analysis

    use_provider(ReplacingProvider(**ANALYSIS))
    _, message = send(TEXT)
    assert correct(client, message).status_code == 404
    assert client.get("/api/corrections").json() == client.get("/api/vocabulary").json() == []


def test_unexplained_changes_are_requested_once_more(client, send, use_provider):
    class ForgetfulProvider(FakeProvider):
        async def structured(self, system, messages, output):
            await super().structured(system, messages, output)
            if len(self.requests) == 2:  # The first request was the conversation itself.
                return self.analysis.model_copy(update={"german_words": []})
            return self.analysis

    provider = use_provider(ForgetfulProvider(**ANALYSIS))
    _, message = send(TEXT)
    body = correct(client, message).json()
    assert [w["english"] for w in body["vocabulary"]] == ["train station"]
    assert len(provider.requests) == 3
    assert "bahnhof" in provider.requests[-1][1][0]["content"]


def test_unexplained_words():
    assert unexplained_words("I don’t go there", make_analysis(corrected_text="I don't go there!")) == []
    assert unexplained_words("I go home", make_analysis(corrected_text="I went home")) == ["go"]
