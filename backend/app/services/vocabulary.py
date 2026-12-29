"""Vocabulary Manager: stores words and plans their repetition."""
import re
from datetime import datetime, timedelta
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Vocabulary, VocabularyReview, utc_now

WordType = Literal["noun", "verb", "adjective", "adverb", "preposition", "phrase", "idiom", "other"]
Rating = Literal["again", "hard", "good", "easy"]

# Days until the next repetition for each stage. Stage 0 means "not remembered yet".
INTERVAL_DAYS = (0, 1, 3, 7, 16, 35, 90)
RETRY_DELAY = timedelta(minutes=10)


class VocabularyFinding(BaseModel):
    english: str
    german: str
    example: str
    word_type: WordType
    source: Literal["german_word", "unknown_word", "idiom", "word_mistake"]


class DuplicateWord(ValueError):
    pass


def word_key(english: str) -> str:
    """Treat 'The train station' and 'train station' as the same entry."""
    key = " ".join(english.split()).casefold()
    return re.sub(r"^(to|the|an?) (?=.)", "", key)


def find_word(db: Session, english: str) -> Vocabulary | None:
    return db.scalar(select(Vocabulary).where(Vocabulary.english_key == word_key(english)))


def add_findings(db: Session, findings: list[VocabularyFinding], message_id: int) -> None:
    """Store new words of a message. Known entries keep their learning progress."""
    seen: set[str] = set()
    for finding in findings:
        english, german = finding.english.strip()[:200], finding.german.strip()[:200]
        key = word_key(english)
        if not key or not german or key == german.casefold() or key in seen or find_word(db, english):
            continue
        seen.add(key)
        db.add(Vocabulary(english=english, english_key=key, german=german, example=finding.example.strip(),
                          word_type=finding.word_type, source=finding.source, message_id=message_id))


def add_word(db: Session, english: str, german: str, example: str, description: str, word_type: str) -> Vocabulary:
    if find_word(db, english):
        raise DuplicateWord(f"'{english}' is already in your vocabulary.")
    word = Vocabulary(english=english, english_key=word_key(english), german=german, example=example,
                      description=description, word_type=word_type, source="manual")
    db.add(word)
    db.commit()
    return word


def update_word(db: Session, word: Vocabulary, english: str, german: str, example: str, description: str,
                word_type: str) -> Vocabulary:
    other = find_word(db, english)
    if other and other.id != word.id:
        raise DuplicateWord(f"'{english}' is already in your vocabulary.")
    word.english, word.english_key = english, word_key(english)
    word.german, word.example, word.description, word.word_type = german, example, description, word_type
    db.commit()
    return word


def next_stage(stage: int, rating: Rating) -> int:
    if rating == "again":
        return 0
    step = {"hard": 0, "good": 1, "easy": 2}[rating]
    return min(max(stage + step, 1), len(INTERVAL_DAYS) - 1)


def review_word(db: Session, word: Vocabulary, rating: Rating, now: datetime | None = None) -> Vocabulary:
    now = now or utc_now()
    word.stage = next_stage(word.stage, rating)
    word.due_at = now + (timedelta(days=INTERVAL_DAYS[word.stage]) if word.stage else RETRY_DELAY)
    word.reviews.append(VocabularyReview(rating=rating, stage=word.stage, reviewed_at=now))
    word.review_count += 1
    db.commit()
    return word
