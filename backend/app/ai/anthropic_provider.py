from anthropic import AsyncAnthropic
from .base import AIProvider
from .prompts import SYSTEM_PROMPT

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
