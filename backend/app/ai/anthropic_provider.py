from anthropic import AsyncAnthropic

from .base import AIProvider, T

MAX_TOKENS = 16000


class AnthropicProvider(AIProvider):
    def __init__(self, api_key: str, model: str):
        self.client = AsyncAnthropic(api_key=api_key)
        self.model = model

    async def reply(self, system: str, messages: list[dict[str, str]]) -> str:
        response = await self.client.messages.create(
            model=self.model, max_tokens=MAX_TOKENS, system=system, messages=messages
        )
        text = "".join(block.text for block in response.content if getattr(block, "type", None) == "text")
        if not text.strip():
            raise RuntimeError("Claude returned an empty response. Please try again.")
        return text

    async def structured(self, system: str, messages: list[dict[str, str]], output: type[T]) -> T:
        response = await self.client.messages.parse(
            model=self.model, max_tokens=MAX_TOKENS, system=system, messages=messages, output_format=output
        )
        if response.stop_reason != "end_turn" or response.parsed_output is None:
            raise RuntimeError(f"Claude returned no usable analysis (stop reason: {response.stop_reason}).")
        return response.parsed_output
