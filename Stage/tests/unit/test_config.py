"""Settings refuse unsafe values, never reveal secrets, and keep admin passwords out of the API."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from vetai.config import (
    AdminSettings,
    Database,
    DbRole,
    MissingCredentialError,
    Settings,
    env_file_path,
)

pytestmark = pytest.mark.unit

APP: dict[str, Any] = {"db_app_password": "app-test-pass-123"}
ADMIN: dict[str, Any] = {
    **APP,
    "db_superuser_password": "superuser-test-pass",
    "db_migrator_password": "migrator-test-pass",
}


def make(**overrides: Any) -> Settings:
    """API settings (app password only)."""
    return Settings(_env_file=None, **{**APP, **overrides})  # type: ignore[call-arg]


def make_admin(**overrides: Any) -> AdminSettings:
    return AdminSettings(_env_file=None, **{**ADMIN, **overrides})  # type: ignore[call-arg]


def test_valid_settings_load() -> None:
    settings = make()
    assert settings.api_host == "127.0.0.1"
    assert settings.allow_external_providers is False


def test_missing_password_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VETAI_DB_APP_PASSWORD", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)  # type: ignore[call-arg]


@pytest.mark.parametrize("bad", ["CHANGE_ME", "short"])
def test_placeholder_or_short_password_is_refused(bad: str) -> None:
    with pytest.raises(ValidationError):
        make(db_app_password=bad)
    with pytest.raises(ValidationError):
        make_admin(db_superuser_password=bad)


def test_reused_password_is_refused() -> None:
    with pytest.raises(ValidationError, match="different"):
        make_admin(db_app_password=ADMIN["db_migrator_password"])


@pytest.mark.parametrize("host", ["0.0.0.0", "192.168.1.10", "example.com"])  # noqa: S104
def test_non_loopback_api_host_is_refused(host: str) -> None:
    with pytest.raises(ValidationError, match="loopback"):
        make(api_host=host)


def test_secrets_do_not_appear_in_repr() -> None:
    text = repr(make_admin()) + str(make_admin())
    for secret in ADMIN.values():
        assert secret not in text


@pytest.mark.safety
def test_api_settings_hold_no_admin_passwords() -> None:
    """Security review item 4: a compromised API process must not yield the superuser."""
    settings = make(db_superuser_password="superuser-test-pass")  # ignored even if present
    assert "db_superuser_password" not in type(settings).model_fields
    for role in (DbRole.SUPERUSER, DbRole.MIGRATOR):
        with pytest.raises(MissingCredentialError):
            settings.password_for(role)
        with pytest.raises(MissingCredentialError):
            settings.conninfo(Database.AUDIT, role)


def test_conninfo_uses_fixed_role_and_timeouts() -> None:
    info = make().conninfo(Database.AUDIT, DbRole.APP)
    assert info["user"] == "vetai_app"
    assert info["dbname"] == "vetai_audit"
    assert info["password"] == APP["db_app_password"]
    assert "lock_timeout=3000" in str(info["options"])
    assert "options" not in make_admin().conninfo(Database.AUDIT, DbRole.MIGRATOR)


def test_env_file_lives_outside_the_repo(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("VETAI_ENV_FILE", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert env_file_path() == tmp_path / "vetai" / ".env"
    monkeypatch.setenv("VETAI_ENV_FILE", str(tmp_path / "custom.env"))
    assert env_file_path() == tmp_path / "custom.env"
    assert "OneDrive" not in str(env_file_path())
