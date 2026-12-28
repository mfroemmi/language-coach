from .mock import MockProvider
from .anthropic_provider import AnthropicProvider
from ..config import settings

def get_provider():
    name = settings.ai_provider.strip().lower()
    if name == "anthropic":
        if not settings.anthropic_api_key:
            raise RuntimeError("ANTHROPIC_API_KEY is missing. Add it to .env.")
        return AnthropicProvider(settings.anthropic_api_key, settings.anthropic_model)
    if name == "mock":
        return MockProvider()
    raise RuntimeError(f"AI_PROVIDER '{settings.ai_provider}' is not supported. Use 'mock' or 'anthropic'.")
