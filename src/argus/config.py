from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    data_dir: Path = Path("./data")
    db: Path = Path("./data/memory.sqlite3")
    image_dir: Path = Path("./data/images")
    ollama_base_url: str = "http://localhost:11434"
    ollama_text_model: str = "llama3.2"
    ollama_vision_model: str = "llama3.2-vision"
    ollama_embedding_model: str = "all-minilm"
    require_ollama: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="ARGUS_",
        extra="ignore",
    )

def get_settings() -> Settings:
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.image_dir.mkdir(parents=True, exist_ok=True)
    settings.db.parent.mkdir(parents=True, exist_ok=True)
    return settings
