from .mock import MockProvider
from .anthropic_provider import AnthropicProvider
from ..config import settings

def get_provider():
    if settings.ai_provider.lower() == "anthropic":
        if not settings.anthropic_api_key:
            raise RuntimeError("ANTHROPIC_API_KEY is missing. Add it to .env.")
        return AnthropicProvider(settings.anthropic_api_key, settings.anthropic_model)
    return MockProvider()
