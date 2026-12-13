import os
from dataclasses import dataclass, field
from pathlib import Path


def load_env_file(path: Path) -> None:
    """Read KEY=value lines into the environment. Real environment variables win; blanks are ignored."""
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, sep, value = line.partition("=")
            if sep and value.strip() and not key.lstrip().startswith("#"):
                os.environ.setdefault(key.strip(), value.strip())


load_env_file(Path(__file__).resolve().parent.parent / ".env")
if os.getenv("LOCALAPPDATA"):
    load_env_file(Path(os.environ["LOCALAPPDATA"]) / "JobPilot" / ".env")


@dataclass(frozen=True)
class Settings:
    # Fernet key (urlsafe base64, 32 bytes). Generate: python -m jobagent.security
    encryption_key: str = os.getenv("JOBAGENT_ENCRYPTION_KEY", "")
    secret_key: str = os.getenv("JOBAGENT_SECRET_KEY", "")  # signs login tokens
    data_dir: Path = Path(os.getenv("JOBAGENT_DATA_DIR", "./data"))
    headless: bool = os.getenv("JOBAGENT_HEADLESS", "1") == "1"
    max_concurrent_browsers: int = int(os.getenv("JOBAGENT_MAX_BROWSERS", "2"))
    navigation_timeout_ms: int = int(os.getenv("JOBAGENT_NAV_TIMEOUT_MS", "30000"))
    otp_wait_seconds: int = int(os.getenv("JOBAGENT_OTP_WAIT_S", "300"))
    session_ttl_hours: int = int(os.getenv("JOBAGENT_SESSION_TTL_H", "72"))
    anthropic_model: str = os.getenv("JOBAGENT_LLM_MODEL", "claude-opus-5-5")
    use_llm: bool = os.getenv("JOBAGENT_USE_LLM", "0") == "1"
    # Optional job-search keys. Search works without them; these add more results.
    adzuna_app_id: str = os.getenv("ADZUNA_APP_ID", "")
    adzuna_app_key: str = os.getenv("ADZUNA_APP_KEY", "")
    adzuna_country: str = os.getenv("ADZUNA_COUNTRY", "in")
    serpapi_key: str = os.getenv("SERPAPI_KEY", "")  # Google Jobs results


settings = Settings()
