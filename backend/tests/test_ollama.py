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
    with pytest.raises(RuntimeError, match="could not finish its analysis"):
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
    assert body["options"] == {"num_ctx": 8192, "num_predict": 1000}
    assert body["messages"] == [{"role": "system", "content": SYSTEM_PROMPT}, *MESSAGES]


@pytest.mark.parametrize("response, expected", [
    (httpx.Response(404, json={"error": "model 'test-model' not found"}), "ollama pull test-model"),
    (httpx.Response(404, text="404 page not found"), "HTTP 404"),
    (httpx.Response(500, json={"error": "out of memory"}), "out of memory"),
    (httpx.Response(400, json={"error": "the prompt is longer than the context length currently available"}),
     "too long for the AI model"),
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


@pytest.mark.parametrize("content, expected", [
    ("One. Two is good! And then we wen", "One. Two is good!"),
    ('She said "Hello." Then sh', 'She said "Hello."'),
    ("No sentence end he", "No sentence end he…"),
])
def test_cut_off_reply_ends_with_a_full_sentence(content, expected):
    assert reply(lambda r: httpx.Response(200, json={"message": {"content": content}, "done_reason": "length"})) == expected
    assert reply(lambda r: httpx.Response(200, json={"message": {"content": content}, "done_reason": "stop"})) == content


def test_cut_off_analysis_is_retried_with_repeat_penalty():
    answers = iter([{"message": {"content": '{"value": '}, "done_reason": "length"},
                    {"message": {"content": '{"value": 1}'}, "done_reason": "stop"}])
    options = []

    def handler(request):
        options.append(json.loads(request.content)["options"])
        return httpx.Response(200, json=next(answers))

    assert asyncio.run(make_provider(handler).structured(SYSTEM_PROMPT, MESSAGES, Answer)).value == 1
    assert "repeat_penalty" not in options[0] and options[1]["repeat_penalty"] > 1


def test_long_messages_get_longer_analyses():
    limits = []

    def handler(request):
        limits.append(json.loads(request.content)["options"]["num_predict"])
        return httpx.Response(200, json={"message": {"content": '{"value": 1}'}})

    for length in (10, 1000, 12000):
        asyncio.run(make_provider(handler).structured("", [{"role": "user", "content": "x" * length}], Answer))
    assert limits == [1510, 2500, 4000]
