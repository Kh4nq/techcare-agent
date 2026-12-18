"""Offline by default; resolve all relative paths against this project."""
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from common.contracts import ErrorCode
from common.errors import TechCareError

ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="TECHCARE_", env_file=ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )
    mode: Literal["mock", "real"] = "mock"
    llm_base_url: str = ""
    llm_model: str = ""
    llm_api_key: SecretStr = SecretStr("")
    llm_output_format: Literal["json_schema", "json_object"] = "json_schema"
    timeout_seconds: float = Field(default=30, gt=0)
    max_steps: int = Field(default=8, ge=1, le=50)
    max_repeated_calls: int = Field(default=2, ge=1, le=5)
    schema_retries: int = Field(default=2, ge=0, le=2)
    data_dir: Path = Path("data")
    state_dir: Path = Path(".local/state")
    runs_dir: Path = Path("runs")
    retrieval_backend: Literal["bm25"] = "bm25"
    embedding_backend: Literal["none", "openai_compatible"] = "none"
    embedding_model: str = ""
    seed: int = 42

    def resolve(self, path: Path) -> Path:
        return path if path.is_absolute() else ROOT / path

    def require_real(self) -> None:
        if not (self.llm_base_url and self.llm_model and self.llm_api_key.get_secret_value()):
            raise TechCareError(ErrorCode.INVALID_INPUT, "Configure the local LLM endpoint, model and key")
