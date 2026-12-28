from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_DIR = Path(__file__).resolve().parents[2]

class Settings(BaseSettings):
    anthropic_api_key: str = ""
    ai_provider: str = "mock"
    anthropic_model: str = "claude-3-7-sonnet-latest"
    database_path: str = "../data/database/language_coach.db"
    model_config = SettingsConfigDict(env_file=PROJECT_DIR / ".env", extra="ignore")

    @property
    def resolved_database_path(self) -> Path:
        path = Path(self.database_path)
        if not path.is_absolute():
            path = (PROJECT_DIR / path).resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

settings = Settings()
