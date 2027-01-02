from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from .models import DEFAULT_TITLE
from .services.vocabulary import Rating, WordType

# SQLite returns UTC times without a time zone; browsers would read them as local time.
UtcDatetime = Annotated[datetime, AfterValidator(
    lambda value: value if value.tzinfo else value.replace(tzinfo=timezone.utc))]
Word = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class OrmModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=12000)


class VocabularyWrite(BaseModel):
    english: Word
    german: Word
    example: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""
    word_type: WordType = "other"


class VocabularyRead(OrmModel):
    id: int
    english: str
    german: str
    example: str
    description: str
    word_type: str
    source: str
    created_at: UtcDatetime
    stage: int
    review_count: int
    due_at: UtcDatetime
    knowledge: str
    is_due: bool


class LookupCreate(BaseModel):
    term: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    sentence: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""


class LookupRead(BaseModel):
    english: str
    german: str
    description: str
    example: str
    word_type: WordType
    is_saved: bool


class ReviewCreate(BaseModel):
    rating: Rating


class CorrectionItemRead(OrmModel):
    id: int
    kind: str
    category: str
    original: str
    corrected: str
    explanation: str
    rule: str


class CorrectionRead(OrmModel):
    id: int
    message_id: int
    original_text: str
    corrected_text: str
    alternatives: list[str]
    positives: list[str]
    items: list[CorrectionItemRead]
    vocabulary: list[VocabularyRead]
    created_at: UtcDatetime


class MessageRead(OrmModel):
    id: int
    role: str
    content: str
    created_at: UtcDatetime
    correction: CorrectionRead | None = None


class AnkiStatus(BaseModel):
    enabled: bool
    pending: int = 0
    problem: str = ""


class MessageExchange(BaseModel):
    user_message: MessageRead
    assistant_message: MessageRead


class ConversationCreate(BaseModel):
    title: Word = DEFAULT_TITLE


class ConversationRename(BaseModel):
    title: Word


class ConversationTitle(OrmModel):
    id: int
    title: str
    updated_at: UtcDatetime


class ConversationSummary(OrmModel):
    id: int
    title: str
    created_at: UtcDatetime
    updated_at: UtcDatetime
    message_count: int


class ConversationRead(OrmModel):
    id: int
    title: str
    created_at: UtcDatetime
    updated_at: UtcDatetime
    messages: list[MessageRead] = Field(default_factory=list)
