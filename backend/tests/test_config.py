import pytest

from app.ai.anthropic_provider import AnthropicProvider
from app.ai.factory import get_provider
from app.ai.mock import MockProvider
from app.config import PROJECT_DIR, Settings, settings


def test_default_database_path_is_inside_project(monkeypatch):
    monkeypatch.delenv("DATABASE_PATH")
    path = Settings(_env_file=None).resolved_database_path
    assert path == PROJECT_DIR / "data" / "database" / "language_coach.db"


def test_env_example_matches_defaults(monkeypatch):
    for name in ("DATABASE_PATH", "AI_PROVIDER", "ANTHROPIC_API_KEY", "ANTHROPIC_MODEL"):
        monkeypatch.delenv(name, raising=False)
    assert Settings(_env_file=PROJECT_DIR / ".env.example") == Settings(_env_file=None)


def test_provider_selection(monkeypatch):
    assert isinstance(get_provider(), MockProvider)
    monkeypatch.setattr(settings, "ai_provider", "anthropic")
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        get_provider()
    monkeypatch.setattr(settings, "anthropic_api_key", "test")
    assert isinstance(get_provider(), AnthropicProvider)


def test_unknown_provider_is_not_silently_mocked(monkeypatch):
    monkeypatch.setattr(settings, "ai_provider", "ollama")
    with pytest.raises(RuntimeError, match="not supported"):
        get_provider()
