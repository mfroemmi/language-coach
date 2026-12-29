import logging
import re

import httpx
from pydantic import ValidationError

from .base import AIProvider, T

logger = logging.getLogger(__name__)

# Loading a model can take more than a minute, so keep it in memory between messages.
KEEP_ALIVE = "30m"
# Limits stop models that repeat themselves endlessly. Longer messages need longer analyses.
MAX_REPLY_TOKENS = 1000
MIN_STRUCTURED_TOKENS = 1500
MAX_STRUCTURED_TOKENS = 4000
STRUCTURED_ATTEMPTS = 2


class OllamaProvider(AIProvider):
    def __init__(self, base_url: str, model: str, timeout: float, num_ctx: int,
                 transport: httpx.AsyncBaseTransport | None = None):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.num_ctx = num_ctx
        self.transport = transport

    async def reply(self, system: str, messages: list[dict[str, str]]) -> str:
        content, cut_off = await self._chat(system, messages, {"num_predict": MAX_REPLY_TOKENS})
        return _until_last_sentence(content) if cut_off else content

    async def structured(self, system: str, messages: list[dict[str, str]], output: type[T]) -> T:
        limit = min(MIN_STRUCTURED_TOKENS + sum(len(m["content"]) for m in messages), MAX_STRUCTURED_TOKENS)
        for attempt in range(STRUCTURED_ATTEMPTS):
            # The first attempt is as predictable as possible, a retry has to differ from it.
            options = {"temperature": 0.4 * attempt, "num_predict": limit}
            if attempt:
                options["repeat_penalty"] = 1.15
            content, cut_off = await self._chat(system, messages, options, output.model_json_schema())
            try:
                return output.model_validate_json(content)
            except ValidationError as exc:
                logger.warning("Attempt %d returned an invalid %s (%d problems, cut off: %s)",
                               attempt + 1, output.__name__, exc.error_count(), cut_off)
        raise RuntimeError(f"The model '{self.model}' could not finish its analysis. Please try again.")

    async def _chat(self, system: str, messages: list[dict[str, str]], options: dict,
                    schema: dict | None = None) -> tuple[str, bool]:
        """Return the answer and whether it was cut off at a token limit."""
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, *messages],
            "stream": False,
            "keep_alive": KEEP_ALIVE,
            "options": {"num_ctx": self.num_ctx, **options},
        }
        if schema:
            payload["format"] = schema
        try:
            # trust_env=False: a system proxy must not intercept requests to the local server.
            async with httpx.AsyncClient(timeout=httpx.Timeout(self.timeout, connect=5), trust_env=False,
                                         transport=self.transport) as client:
                response = await client.post(f"{self.base_url}/api/chat", json=payload)
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise RuntimeError(f"Ollama is not reachable at {self.base_url}. Please start Ollama.") from exc
        except httpx.TimeoutException as exc:
            raise RuntimeError(f"Ollama did not answer within {self.timeout:g} seconds. "
                               "Try again or increase OLLAMA_TIMEOUT in .env.") from exc
        except (httpx.HTTPError, httpx.InvalidURL) as exc:
            raise RuntimeError(f"The request to Ollama failed: {exc}") from exc

        try:
            body = response.json()
        except ValueError:
            body = None
        if not isinstance(body, dict):
            body = {}
        error = body.get("error")
        if response.status_code == 404 and error and "not found" in str(error):
            raise RuntimeError(f"The model '{self.model}' is not installed. Run: ollama pull {self.model}")
        if error and "longer than the context" in str(error):
            raise RuntimeError("This text is too long for the AI model. Please send it in smaller parts.")
        if response.is_error or error:
            raise RuntimeError(f"Ollama returned an error: {error or f'HTTP {response.status_code}'}")
        message = body.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError("Ollama returned an empty response. Please try again.")
        return content.strip(), body.get("done_reason") == "length"


def _until_last_sentence(text: str) -> str:
    """Drop an unfinished last sentence, if there is a finished one before it."""
    match = re.match(r".*[.!?…][\"'”’)*]*(?=\s)", text, re.S)
    return match[0] if match else text + "…"
