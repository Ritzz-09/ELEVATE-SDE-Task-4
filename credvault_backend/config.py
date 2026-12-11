"""Configuration settings for the CredVault full-stack server."""

from dataclasses import dataclass
import os
from pathlib import Path
import secrets


BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "credvault.db"
DEFAULT_FRONTEND_DIR = BASE_DIR / "frontend"


@dataclass(frozen=True)
class Config:
    host: str
    port: int
    db_path: str
    auth_secret: str
    token_ttl_seconds: int
    admin_username: str
    admin_password: str
    seed_sample_data: bool
    cors_origin: str
    frontend_dir: Path = DEFAULT_FRONTEND_DIR


def load_config() -> Config:
    """Load configuration from environment variables with sensible local defaults."""
    frontend_env = os.environ.get("FRONTEND_DIR")
    return Config(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "5000")),
        db_path=os.environ.get("DB_PATH", str(DEFAULT_DB_PATH)),
        auth_secret=os.environ.get("AUTH_SECRET") or secrets.token_hex(32),
        token_ttl_seconds=int(os.environ.get("TOKEN_TTL_SECONDS", "86400")),
        admin_username=os.environ.get("ADMIN_USERNAME", "admin"),
        admin_password=os.environ.get("ADMIN_PASSWORD", "admin"),
        seed_sample_data=os.environ.get("SEED_SAMPLE_DATA", "true").lower() in ("1", "true", "yes"),
        cors_origin=os.environ.get("CORS_ORIGIN", "*"),
        frontend_dir=Path(frontend_env).resolve() if frontend_env else DEFAULT_FRONTEND_DIR,
    )
