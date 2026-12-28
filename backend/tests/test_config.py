import pytest

from app.ai.anthropic_provider import AnthropicProvider
from app.ai.factory import get_provider
from app.ai.mock import MockProvider
from app.ai.ollama_provider import OllamaProvider
from app.config import PROJECT_DIR, Settings, settings


def test_default_database_path_is_inside_project(monkeypatch):
    monkeypatch.delenv("DATABASE_PATH")
    path = Settings(_env_file=None).resolved_database_path
    assert path == PROJECT_DIR / "data" / "database" / "language_coach.db"


def test_env_example_matches_defaults(monkeypatch):
    for name in ("DATABASE_PATH", "AI_PROVIDER", "AI_CONTEXT_MESSAGES", "ANTHROPIC_API_KEY", "ANTHROPIC_MODEL",
                 "OLLAMA_BASE_URL", "OLLAMA_MODEL", "OLLAMA_TIMEOUT", "OLLAMA_NUM_CTX"):
        monkeypatch.delenv(name, raising=False)
    assert Settings(_env_file=PROJECT_DIR / ".env.example") == Settings(_env_file=None)


def test_provider_selection(monkeypatch):
    assert isinstance(get_provider(), MockProvider)
    monkeypatch.setattr(settings, "ai_provider", " Ollama ")
    monkeypatch.setattr(settings, "ollama_model", "other-model")
    provider = get_provider()
    assert isinstance(provider, OllamaProvider)
    assert provider.model == "other-model"
    monkeypatch.setattr(settings, "ai_provider", "anthropic")
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        get_provider()
    monkeypatch.setattr(settings, "anthropic_api_key", "test")
    assert isinstance(get_provider(), AnthropicProvider)


def test_unknown_provider_is_not_silently_mocked(monkeypatch):
    monkeypatch.setattr(settings, "ai_provider", "unknown")
    with pytest.raises(RuntimeError, match="not supported"):
        get_provider()
