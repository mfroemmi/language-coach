from datetime import datetime, timedelta, timezone

import pytest

from app.database import SessionLocal
from app.models import Vocabulary
from app.services.vocabulary import INTERVAL_DAYS, next_stage, review_word, word_key
from tests.fakes import FakeProvider

WORD = {"english": "train station", "german": "Bahnhof", "example": "It is near.", "word_type": "noun"}


def add(client, **changes):
    return client.post("/api/vocabulary", json=WORD | changes)


def test_add_edit_delete(client):
    word = add(client).json()
    assert (word["knowledge"], word["is_due"], word["source"]) == ("new", True, "manual")
    assert word["created_at"].endswith("Z")
    assert add(client, english=" The Train  Station ").status_code == 409
    assert add(client, english="  ").status_code == 422
    other = add(client, english="to go", german="gehen").json()
    url = f"/api/vocabulary/{other['id']}"
    assert client.put(url, json=WORD).status_code == 409
    assert client.put(url, json=WORD | {"english": "walk"}).json()["english"] == "walk"
    client.post(f"{url}/review", json={"rating": "good"})
    assert client.delete(url).status_code == 204
    assert client.delete(url).status_code == 404
    assert [w["english"] for w in client.get("/api/vocabulary").json()] == ["train station"]


def test_word_key():
    assert word_key("To Go") == word_key("go")
    assert word_key("the") == "the"
    assert word_key("theatre") == "theatre"


def test_next_stage():
    last = len(INTERVAL_DAYS) - 1
    assert [next_stage(0, r) for r in ("again", "hard", "good", "easy")] == [0, 1, 1, 2]
    assert [next_stage(3, r) for r in ("again", "hard", "good", "easy")] == [0, 3, 4, 5]
    assert next_stage(last, "easy") == last


@pytest.mark.parametrize("rating, delay", [
    ("again", timedelta(minutes=10)), ("good", timedelta(days=1)), ("easy", timedelta(days=3))])
def test_review_plans_next_date(client, rating, delay):
    word_id = add(client).json()["id"]
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    with SessionLocal() as db:
        word = review_word(db, db.get(Vocabulary, word_id), rating, now)
        assert word.due_at.replace(tzinfo=timezone.utc) == now + delay
        assert [r.rating for r in word.reviews] == [rating]


def test_reviewed_words_leave_the_due_list_until_known(client):
    word = add(client).json()
    assert len(client.get("/api/vocabulary?due=true").json()) == 1
    states = [client.post(f"/api/vocabulary/{word['id']}/review", json={"rating": "good"}).json()["knowledge"]
              for _ in range(4)]
    assert states == ["learning", "learning", "learning", "known"]
    assert client.get("/api/vocabulary?due=true").json() == []
    assert client.post(f"/api/vocabulary/{word['id']}/review", json={"rating": "x"}).status_code == 422


def test_detected_word_keeps_existing_progress(client, send, use_provider):
    word = add(client).json()
    client.post(f"/api/vocabulary/{word['id']}/review", json={"rating": "easy"})
    use_provider(FakeProvider(vocabulary=[WORD | {"german": "Station", "source": "german_word"}]))
    _, message = send("Where is the Bahnhof?")
    client.post(f"/api/messages/{message['id']}/correction")
    words = client.get("/api/vocabulary").json()
    assert [(w["german"], w["stage"]) for w in words] == [("Bahnhof", 2)]
