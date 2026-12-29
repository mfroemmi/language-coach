from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

# From this repetition stage on, a word counts as known (interval of 16 days).
KNOWN_STAGE = 4
# Conversations with this title are named automatically.
DEFAULT_TITLE = "English conversation"


def utc_now():
    return datetime.now(timezone.utc)


class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(200), default=DEFAULT_TITLE)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    messages: Mapped[list["Message"]] = relationship(back_populates="conversation",
        cascade="all, delete-orphan", order_by="Message.id")


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id"), index=True)
    role: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    conversation: Mapped[Conversation] = relationship(back_populates="messages")
    correction: Mapped["Correction | None"] = relationship(back_populates="message", cascade="all, delete-orphan")
    vocabulary: Mapped[list["Vocabulary"]] = relationship(order_by="Vocabulary.id")


class Correction(Base):
    __tablename__ = "corrections"
    id: Mapped[int] = mapped_column(primary_key=True)
    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id"), unique=True)
    corrected_text: Mapped[str] = mapped_column(Text)
    alternatives: Mapped[list[str]] = mapped_column(JSON, default=list)
    positives: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    message: Mapped[Message] = relationship(back_populates="correction")
    items: Mapped[list["CorrectionItem"]] = relationship(cascade="all, delete-orphan", order_by="CorrectionItem.id")

    @property
    def original_text(self) -> str:
        return self.message.content

    @property
    def vocabulary(self) -> list["Vocabulary"]:
        return self.message.vocabulary


class CorrectionItem(Base):
    """One finding. Kept in its own table so that frequent mistakes can be counted."""
    __tablename__ = "correction_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    correction_id: Mapped[int] = mapped_column(ForeignKey("corrections.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # "error" or "style"
    category: Mapped[str] = mapped_column(String(40), index=True)
    original: Mapped[str] = mapped_column(Text)
    corrected: Mapped[str] = mapped_column(Text)
    explanation: Mapped[str] = mapped_column(Text)
    rule: Mapped[str] = mapped_column(Text)


class Vocabulary(Base):
    __tablename__ = "vocabulary"
    id: Mapped[int] = mapped_column(primary_key=True)
    english: Mapped[str] = mapped_column(String(200))
    english_key: Mapped[str] = mapped_column(String(200), unique=True)
    german: Mapped[str] = mapped_column(String(200))
    example: Mapped[str] = mapped_column(Text, default="")
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    word_type: Mapped[str] = mapped_column(String(20), default="other")
    source: Mapped[str] = mapped_column(String(20), default="manual")
    message_id: Mapped[int | None] = mapped_column(ForeignKey("messages.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    stage: Mapped[int] = mapped_column(default=0)
    review_count: Mapped[int] = mapped_column(default=0)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)
    reviews: Mapped[list["VocabularyReview"]] = relationship(cascade="all, delete-orphan",
                                                             order_by="VocabularyReview.id")

    @property
    def knowledge(self) -> str:
        if self.review_count == 0:
            return "new"
        return "known" if self.stage >= KNOWN_STAGE else "learning"

    @property
    def is_due(self) -> bool:
        due_at = self.due_at if self.due_at.tzinfo else self.due_at.replace(tzinfo=timezone.utc)
        return due_at <= utc_now()


class VocabularyReview(Base):
    __tablename__ = "vocabulary_reviews"
    id: Mapped[int] = mapped_column(primary_key=True)
    vocabulary_id: Mapped[int] = mapped_column(ForeignKey("vocabulary.id"), index=True)
    rating: Mapped[str] = mapped_column(String(10))
    stage: Mapped[int]
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
