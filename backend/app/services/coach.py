"""Conversation Coach: keeps a natural English conversation going."""
from ..ai.base import AIProvider
from ..models import Message

COACH_PROMPT = (
    "You are a friendly English conversation partner for a German-speaking learner. "
    "Have a natural, varied conversation in English. React to what the learner actually said, refer back "
    "to earlier statements and interests when it fits, and usually end with one open question. "
    "Match the learner's language level and keep answers short: two to five sentences, no headings or lists "
    "unless the learner asks for them. "
    "Do not correct mistakes and do not comment on the learner's English: a separate tool shows corrections "
    "next to the message. If the learner uses a German word, understand it and naturally use the English "
    "word in your answer. If the learner asks a question about English, answer it clearly. "
    "Do not claim to judge speaking or pronunciation from text."
)


def recent_context(messages: list[Message], limit: int) -> list[dict[str, str]]:
    """Return the latest messages, starting with a user message as AI providers expect."""
    recent = messages[-limit:] if limit > 0 else []
    while recent and recent[0].role != "user":
        recent = recent[1:]
    return [{"role": m.role, "content": m.content} for m in recent]


async def answer(provider: AIProvider, history: list[dict[str, str]], content: str) -> str:
    return await provider.reply(COACH_PROMPT, [*history, {"role": "user", "content": content}])
