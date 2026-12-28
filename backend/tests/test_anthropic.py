import asyncio
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from app.ai.anthropic_provider import AnthropicProvider


class Answer(BaseModel):
    value: int


def make_provider(response):
    calls = []

    async def call(**kwargs):
        calls.append(kwargs)
        return response

    provider = AnthropicProvider("test", "test-model")
    provider.client = SimpleNamespace(messages=SimpleNamespace(create=call, parse=call))
    return provider, calls


def test_reply_and_structured():
    provider, calls = make_provider(SimpleNamespace(
        content=[SimpleNamespace(type="thinking"), SimpleNamespace(type="text", text="Hi")],
        stop_reason="end_turn", parsed_output=Answer(value=1)))
    assert asyncio.run(provider.reply("Prompt", [])) == "Hi"
    assert asyncio.run(provider.structured("Prompt", [], Answer)) == Answer(value=1)
    assert [c["system"] for c in calls] == ["Prompt", "Prompt"]
    assert calls[1]["output_format"] is Answer


def test_refused_analysis_is_an_error():
    provider, _ = make_provider(SimpleNamespace(stop_reason="refusal", parsed_output=None))
    with pytest.raises(RuntimeError, match="refusal"):
        asyncio.run(provider.structured("Prompt", [], Answer))
