import httpx

from .base import AIProvider
from .prompts import SYSTEM_PROMPT

# Loading a model can take more than a minute, so keep it in memory between messages.
KEEP_ALIVE = "30m"


class OllamaProvider(AIProvider):
    def __init__(self, base_url: str, model: str, timeout: float, num_ctx: int,
                 transport: httpx.AsyncBaseTransport | None = None):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.num_ctx = num_ctx
        self.transport = transport

    async def reply(self, messages: list[dict[str, str]]) -> str:
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": SYSTEM_PROMPT}, *messages],
            "stream": False,
            "keep_alive": KEEP_ALIVE,
            "options": {"num_ctx": self.num_ctx},
        }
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
        if response.is_error or error:
            raise RuntimeError(f"Ollama returned an error: {error or f'HTTP {response.status_code}'}")
        message = body.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError("Ollama returned an empty response. Please try again.")
        return content.strip()
