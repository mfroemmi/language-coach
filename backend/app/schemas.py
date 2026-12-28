from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=12000)

class MessageRead(BaseModel):
    id: int
    role: str
    content: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class MessageExchange(BaseModel):
    user_message: MessageRead
    assistant_message: MessageRead

class ConversationCreate(BaseModel):
    title: str = Field(default="English conversation", min_length=1, max_length=200)

class ConversationRead(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[MessageRead] = Field(default_factory=list)
    model_config = ConfigDict(from_attributes=True)
