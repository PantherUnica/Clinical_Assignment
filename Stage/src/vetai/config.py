"""Typed settings, loaded from the local env file and the environment (prefix VETAI_).

Two settings classes, so the running service never holds admin credentials (security review item 4):

  Settings       what the API needs: the vetai_app password only.
  AdminSettings  adds the superuser and migrator passwords; used only by setup, migration and backup
                 scripts, never by the API process.

The env file lives OUTSIDE OneDrive (default %LOCALAPPDATA%\\vetai\\.env, override with VETAI_ENV_FILE),
so passwords are never synced to the cloud (security review item 5).

The service refuses to start on a missing or unsafe value instead of guessing. Secrets are held as
SecretStr, so they never appear in repr(), logs or error messages.
"""

from __future__ import annotations

import ipaddress
import os
from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

STAGE_DIR = Path(__file__).resolve().parents[2]
PLACEHOLDER = "CHANGE_ME"
MIN_PASSWORD_LENGTH = 12


def local_root() -> Path:
    """Per-user folder outside OneDrive for secrets, the virtual environment, caches and backups."""
    base = (
        os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local/share")
    )
    return Path(base) / "vetai"


def env_file_path() -> Path:
    override = os.environ.get("VETAI_ENV_FILE")
    return Path(override) if override else local_root() / ".env"


class Database(StrEnum):
    """The four separated stores (ADR-002). Knowledge, patient data, agent state and audit never mix."""

    KNOWLEDGE = "vetai_knowledge"
    PATIENT = "vetai_patient"
    AGENT_STATE = "vetai_agent_state"
    AUDIT = "vetai_audit"


class DbRole(StrEnum):
    """Database roles. Names are fixed because migrations grant privileges to them by name."""

    SUPERUSER = "postgres"
    MIGRATOR = "vetai_migrator"
    APP = "vetai_app"


class MissingCredentialError(PermissionError):
    """This process was not given the password for that role (the API never holds admin passwords)."""


def _check_password(value: SecretStr) -> SecretStr:
    secret = value.get_secret_value()
    if secret == PLACEHOLDER:
        raise ValueError(f"still set to {PLACEHOLDER}; put a real password in the env file")
    if len(secret) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"must be at least {MIN_PASSWORD_LENGTH} characters")
    return value


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="VETAI_",
        env_file=env_file_path(),
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    environment: Literal["development", "test", "sandbox", "staging", "production"] = "development"

    db_host: str = "127.0.0.1"
    db_port: int = Field(default=55432, ge=1, le=65535)
    db_app_password: SecretStr
    # vetai_app sessions give up instead of hanging: a stuck lock becomes a clean 503 (review item 8).
    db_lock_timeout_ms: int = Field(default=3_000, ge=100, le=60_000)
    db_statement_timeout_ms: int = Field(default=10_000, ge=500, le=300_000)

    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    max_request_bytes: int = Field(default=32_768, ge=1_024, le=1_000_000)
    max_question_chars: int = Field(default=4_000, ge=100, le=20_000)

    allow_external_providers: bool = False
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @field_validator("db_app_password")
    @classmethod
    def _real_app_password(cls, value: SecretStr) -> SecretStr:
        return _check_password(value)

    @field_validator("api_host", "db_host")
    @classmethod
    def _loopback_only(cls, value: str) -> str:
        # There is no login yet (Phase 5), so nothing may listen on, or connect beyond, this machine.
        if value == "localhost":
            return value
        try:
            if ipaddress.ip_address(value).is_loopback:
                return value
        except ValueError:
            pass
        raise ValueError("must be a loopback address (127.0.0.1, ::1 or localhost) until login exists")

    def password_for(self, role: DbRole) -> SecretStr:
        if role is DbRole.APP:
            return self.db_app_password
        raise MissingCredentialError(f"this process has no password for {role.value}")

    def conninfo(self, database: Database | str, role: DbRole) -> dict[str, str | int]:
        """Connection keyword arguments for psycopg (escaped by make_conninfo, never a URL string)."""
        info: dict[str, str | int] = {
            "host": self.db_host,
            "port": self.db_port,
            "dbname": str(database),
            "user": role.value,
            "password": self.password_for(role).get_secret_value(),
            "connect_timeout": 5,
            "application_name": "vetai",
        }
        if role is DbRole.APP:
            info["options"] = (
                f"-c lock_timeout={self.db_lock_timeout_ms}"
                f" -c statement_timeout={self.db_statement_timeout_ms}"
            )
        return info


class AdminSettings(Settings):
    """For setup, migration and backup scripts only. Never constructed by the API."""

    db_superuser_password: SecretStr
    db_migrator_password: SecretStr

    @field_validator("db_superuser_password", "db_migrator_password")
    @classmethod
    def _real_admin_password(cls, value: SecretStr) -> SecretStr:
        return _check_password(value)

    @model_validator(mode="after")
    def _distinct_passwords(self) -> AdminSettings:
        secrets = {
            self.db_superuser_password.get_secret_value(),
            self.db_migrator_password.get_secret_value(),
            self.db_app_password.get_secret_value(),
        }
        if len(secrets) != 3:
            raise ValueError("superuser, migrator and app passwords must all be different")
        return self

    def password_for(self, role: DbRole) -> SecretStr:
        if role is DbRole.SUPERUSER:
            return self.db_superuser_password
        if role is DbRole.MIGRATOR:
            return self.db_migrator_password
        return self.db_app_password


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Settings for the running service: app credentials only."""
    return Settings()  # values come from the environment and the env file


@lru_cache(maxsize=1)
def get_admin_settings() -> AdminSettings:
    """Settings for admin scripts (setup, migrations, backup)."""
    return AdminSettings()
