from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_DIR = Path(__file__).resolve().parents[2]

class Settings(BaseSettings):
    anthropic_api_key: str = ""
    ai_provider: str = "ollama"
    # Number of earlier messages sent to the AI as context.
    ai_context_messages: int = Field(default=20, ge=0)
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "gemma3:12b"
    ollama_timeout: float = Field(default=300, gt=0)
    ollama_num_ctx: int = Field(default=8192, gt=0)
    anthropic_model: str = "claude-sonnet-5-6"
    # Sends new words to Anki on this computer, which syncs them with AnkiWeb.
    anki_auto_sync: bool = False
    anki_connect_url: str = "http://127.0.0.1:8765"
    database_path: str = "data/database/language_coach.db"
    model_config = SettingsConfigDict(env_file=PROJECT_DIR / ".env", extra="ignore")

    @property
    def data_dir(self) -> Path:
        return self.resolved_database_path.parent.parent

    @property
    def resolved_database_path(self) -> Path:
        path = Path(self.database_path)
        if not path.is_absolute():
            path = (PROJECT_DIR / path).resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

settings = Settings()
