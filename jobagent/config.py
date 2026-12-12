import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv("JOBAGENT_DB_URL", "sqlite:///./jobagent.db")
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


settings = Settings()
