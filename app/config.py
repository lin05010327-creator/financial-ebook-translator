import os
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("DATA_DIR", str(BASE_DIR / "data")))
UPLOAD_DIR = DATA_DIR / "uploads"
RESULT_DIR = DATA_DIR / "results"
TASK_DIR = DATA_DIR / "tasks"
STATIC_DIR = BASE_DIR / "static"

for directory in [UPLOAD_DIR, RESULT_DIR, TASK_DIR]:
    directory.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4.1-mini", alias="OPENAI_MODEL")
    access_password: str | None = Field(default=None, alias="ACCESS_PASSWORD")

    ocr_provider: str = Field(default="auto", alias="OCR_PROVIDER")
    max_file_mb: int = Field(default=200, alias="MAX_FILE_MB")
    max_translation_chars_per_batch: int = Field(default=6000, alias="MAX_TRANSLATION_CHARS_PER_BATCH")
    max_ocr_pages: int = Field(default=80, alias="MAX_OCR_PAGES")


settings = Settings()
