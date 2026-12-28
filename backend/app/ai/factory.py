from .base import AIProvider
from .mock import MockProvider
from .anthropic_provider import AnthropicProvider
from .ollama_provider import OllamaProvider
from ..config import settings

def get_provider() -> AIProvider:
    name = settings.ai_provider.strip().lower()
    if name == "ollama":
        return OllamaProvider(settings.ollama_base_url, settings.ollama_model,
                              settings.ollama_timeout, settings.ollama_num_ctx)
    if name == "anthropic":
        if not settings.anthropic_api_key:
            raise RuntimeError("ANTHROPIC_API_KEY is missing. Add it to .env.")
        return AnthropicProvider(settings.anthropic_api_key, settings.anthropic_model)
    if name == "mock":
        return MockProvider()
    raise RuntimeError(f"AI_PROVIDER '{settings.ai_provider}' is not supported. Use 'ollama', 'anthropic' or 'mock'.")
