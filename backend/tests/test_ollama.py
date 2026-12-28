import asyncio
import json

import httpx
import pytest
from pydantic import BaseModel

from app.ai.ollama_provider import OllamaProvider

SYSTEM_PROMPT = "Be nice."
MESSAGES = [{"role": "user", "content": "Hello"}]


class Answer(BaseModel):
    value: int


def make_provider(handler):
    return OllamaProvider("http://ollama.test/", "test-model", 10, 8192, httpx.MockTransport(handler))


def reply(handler):
    return asyncio.run(make_provider(handler).reply(SYSTEM_PROMPT, MESSAGES))


def test_structured_answer_is_validated_and_retried():
    contents = iter(["not json", '{"value": 7}'])
    bodies = []

    def handler(request):
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json={"message": {"content": next(contents)}})

    assert asyncio.run(make_provider(handler).structured(SYSTEM_PROMPT, MESSAGES, Answer)) == Answer(value=7)
    assert [body["format"] for body in bodies] == [Answer.model_json_schema()] * 2
    assert bodies[0]["options"]["temperature"] != bodies[1]["options"]["temperature"]


def test_structured_answer_gives_up_with_clear_error():
    with pytest.raises(RuntimeError, match="unusable analysis"):
        asyncio.run(make_provider(lambda r: httpx.Response(200, json={"message": {"content": "{}"}}))
                    .structured(SYSTEM_PROMPT, MESSAGES, Answer))


def test_reply_sends_prompt_and_settings():
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={"message": {"role": "assistant", "content": " Hi there! \n"}})

    assert reply(handler) == "Hi there!"
    assert str(requests[0].url) == "http://ollama.test/api/chat"
    body = json.loads(requests[0].content)
    assert body["model"] == "test-model"
    assert body["stream"] is False
    assert body["options"] == {"num_ctx": 8192}
    assert body["messages"] == [{"role": "system", "content": SYSTEM_PROMPT}, *MESSAGES]


@pytest.mark.parametrize("response, expected", [
    (httpx.Response(404, json={"error": "model 'test-model' not found"}), "ollama pull test-model"),
    (httpx.Response(404, text="404 page not found"), "HTTP 404"),
    (httpx.Response(500, json={"error": "out of memory"}), "out of memory"),
    (httpx.Response(502, text="<html>"), "HTTP 502"),
    (httpx.Response(200, json={"message": {"content": "  "}}), "empty response"),
    (httpx.Response(200, json=[]), "empty response"),
])
def test_error_responses(response, expected):
    with pytest.raises(RuntimeError, match=expected):
        reply(lambda request: response)


@pytest.mark.parametrize("error, expected", [
    (httpx.ConnectError("refused"), "not reachable"),
    (httpx.ConnectTimeout("slow"), "not reachable"),
    (httpx.ReadTimeout("slow"), "OLLAMA_TIMEOUT"),
    (httpx.ReadError("closed"), "request to Ollama failed"),
])
def test_connection_errors(error, expected):
    def handler(request):
        raise error

    with pytest.raises(RuntimeError, match=expected):
        reply(handler)
