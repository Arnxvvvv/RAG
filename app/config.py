from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Load a tiny .env file without adding a python-dotenv dependency."""
    if not path.is_file():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("\"'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv(BASE_DIR / ".env")


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    static_dir: Path = BASE_DIR / "static"
    sample_dir: Path = BASE_DIR / "sample_docs"
    max_upload_mb: int = 15
    chunk_size: int = 1000
    chunk_overlap: int = 160
    top_k: int = 6
    provider: str = "auto"
    model: str = ""
    anthropic_api_key: str | None = None
    openai_api_key: str | None = None
    ollama_url: str = "http://localhost:11434"
    llm_timeout: int = 60

    @property
    def db_path(self) -> Path:
        return self.data_dir / "rag.db"

    @property
    def upload_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def resolved_provider(self) -> str:
        provider = self.provider.strip().lower()
        if provider != "auto":
            return provider
        if self.anthropic_api_key:
            return "anthropic"
        if self.openai_api_key:
            return "openai"
        return "extractive"

    @property
    def resolved_model(self) -> str:
        if self.model.strip():
            return self.model.strip()
        provider = self.resolved_provider
        if provider == "anthropic":
            return "claude-sonnet-5-5"
        if provider == "openai":
            return "gpt-4o-mini"
        if provider == "ollama":
            return "llama3.2"
        return ""

    @classmethod
    def from_env(cls) -> "Settings":
        data_dir = Path(os.getenv("RAG_DATA_DIR", str(BASE_DIR / "data"))).expanduser()
        return cls(
            data_dir=data_dir.resolve(),
            max_upload_mb=_env_int("RAG_MAX_UPLOAD_MB", 15),
            chunk_size=_env_int("RAG_CHUNK_SIZE", 1000),
            chunk_overlap=_env_int("RAG_CHUNK_OVERLAP", 160),
            top_k=_env_int("RAG_TOP_K", 6),
            provider=os.getenv("RAG_LLM_PROVIDER", "auto"),
            model=os.getenv("RAG_LLM_MODEL", ""),
            anthropic_api_key=os.getenv("ANTHROPIC_API_KEY") or None,
            openai_api_key=os.getenv("OPENAI_API_KEY") or None,
            ollama_url=os.getenv("RAG_OLLAMA_URL", "http://localhost:11434"),
            llm_timeout=_env_int("RAG_LLM_TIMEOUT", 60),
        )