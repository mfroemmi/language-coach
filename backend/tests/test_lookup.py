import pytest

from app.config import settings
from app.services.lookup import DictionaryEntry

ENTRY = {"is_english": True, "expression": "look forward to", "english": "look forward to", "word_type": "phrase", "german": "sich freuen auf",
         "description": " To feel happy about  something in the future. ", "example": "I look forward to summer."}


class DictionaryProvider:
    def __init__(self, **changes):
        self.entry, self.prompts = DictionaryEntry(**(ENTRY | changes)), []

    async def structured(self, system, messages, output):
        self.prompts.append(messages[0]["content"])
        return self.entry


def look_up(client, term="forward", **extra):
    return client.post("/api/vocabulary/lookup", json={"term": term} | extra)


def test_lookup_uses_sentence_and_saves_nothing(client, use_provider):
    provider = use_provider(DictionaryProvider())
    body = look_up(client, sentence="I look forward to it.").json()
    assert body == {"english": "look forward to", "german": "sich freuen auf", "word_type": "phrase",
                    "description": "To feel happy about something in the future.",
                    "example": "I look forward to summer.", "is_saved": False}
    assert "I look forward to it." in provider.prompts[0]
    assert client.get("/api/vocabulary").json() == []

    saved = client.post("/api/vocabulary", json={k: v for k, v in body.items() if k != "is_saved"})
    assert saved.status_code == 201
    assert saved.json()["description"] == body["description"]
    assert look_up(client).json()["is_saved"] is True


@pytest.mark.parametrize("changes", [{"is_english": False}, {"english": " "}, {"german": ""}])
def test_unknown_term(client, use_provider, changes):
    use_provider(DictionaryProvider(**changes))
    response = look_up(client, "xqzt")
    assert response.status_code == 404
    assert "xqzt" in response.json()["detail"]


def test_invalid_and_failed_requests(client, monkeypatch):
    assert look_up(client, "  ").status_code == 422
    assert look_up(client, "x" * 101).status_code == 422
    assert look_up(client).status_code == 502  # The mock provider is no dictionary.
    monkeypatch.setattr(settings, "ai_provider", "anthropic")
    assert "ANTHROPIC_API_KEY" in look_up(client).json()["detail"]


def test_description_can_be_edited(client):
    word = client.post("/api/vocabulary", json={"english": "go", "german": "gehen"}).json()
    assert word["description"] == ""
    changed = client.put(f"/api/vocabulary/{word['id']}",
                         json={"english": "go", "german": "gehen", "description": "To move."}).json()
    assert changed["description"] == "To move."
