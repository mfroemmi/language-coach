from anthropic import AsyncAnthropic
from .base import AIProvider

SYSTEM_PROMPT = (
    "You are a supportive English conversation partner and language coach. "
    "Reply primarily in English. After each learner message, give a correction section "
    "when needed: corrected version, explanations of actual errors, and a natural alternative "
    "when useful. Distinguish errors from stylistic alternatives. If the learner uses German, "
    "explain the relevant English expression. Then continue the conversation naturally. "
    "Do not claim to measure speaking or pronunciation from text."
)

class AnthropicProvider(AIProvider):
    def __init__(self, api_key: str, model: str):
        self.client = AsyncAnthropic(api_key=api_key)
        self.model = model

    async def reply(self, messages: list[dict[str, str]]) -> str:
        response = await self.client.messages.create(
            model=self.model, max_tokens=16000, system=SYSTEM_PROMPT, messages=messages
        )
        return "".join(block.text for block in response.content
                       if getattr(block, "type", None) == "text")
