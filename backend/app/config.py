import json
import logging
import secrets
import time
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")
    database_url: str = "sqlite:///./pilot.sqlite"
    redis_url: str = ""
    task_mode: Literal["thread", "celery"] = "thread"
    app_env: Literal["local", "production"] = "local"
    public_url: str = "http://localhost:5173"
    secret_key: str = ""
    github_client_id: str = ""
    github_client_secret: str = ""
    github_scope: Literal["public_repo", "repo"] = "public_repo"
    model_provider: Literal["offline", "openai", "gemini", "ollama"] = "offline"
    openai_api_key: str = ""
    gemini_api_key: str = ""
    model_name: str = ""
    ollama_url: str = "http://localhost:11434"
    embeddings: Literal["hash", "minilm"] = "hash"
    allow_remote_code: bool = False

    @property
    def oauth(self):
        return bool(self.github_client_id and self.github_client_secret)

    @property
    def production(self):
        return self.app_env == "production"


cfg = Settings()
cfg.public_url = cfg.public_url.rstrip("/")
if cfg.production and (
    not cfg.public_url.startswith("https://")
    or not cfg.database_url.startswith(("postgres://", "postgresql://", "postgresql+psycopg://"))
    or not cfg.redis_url
):
    raise RuntimeError("Production requires an HTTPS public URL, PostgreSQL and Redis.")
if len(cfg.secret_key) < 32:
    if cfg.production or cfg.oauth or cfg.task_mode == "celery":
        raise RuntimeError("Set a secret key of at least 32 random characters.")
    cfg.secret_key = secrets.token_hex(32)
if cfg.task_mode == "celery" and not cfg.redis_url:
    raise RuntimeError("A Redis broker is required for Celery.")
if cfg.model_provider in ("openai", "gemini") and not cfg.allow_remote_code:
    raise RuntimeError(
        "Explicitly enable ALLOW_REMOTE_CODE before sending source to a remote model."
    )
if cfg.database_url.startswith(("postgresql://", "postgres://")):
    cfg.database_url = "postgresql+psycopg://" + cfg.database_url.split("://", 1)[1]

log = logging.getLogger("devpilot")
log.setLevel(logging.INFO)
log.addHandler(logging.StreamHandler())


def event(name, **kwargs):
    log.info(json.dumps(dict(event=name, ts=int(time.time()), **kwargs)))
