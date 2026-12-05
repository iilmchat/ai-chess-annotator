"""T-110: security-валидаторы `Settings` (итерация 34).

Проверяем, что production не запускается с dev-секретами и что CORS не
смешивает `*` с `allow_credentials=True` (его приложение ставит всегда).
Dev/test-окружения должны оставаться запускаемыми с дефолтами.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.config import Settings

_GOOD_SECRET = "a" * 64
#: KI-065: prod-пароль БД должен быть длинным и не dev-дефолтом.
_GOOD_DB_PASSWORD = "prod-db-password-4f9c2a7e"


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "cors_origins": "https://chess.example.com",
        "admin_api_key": "prod-admin-token",
        "postgres_password": _GOOD_DB_PASSWORD,
        "auth_cookie_secure": True,
    }
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


def test_dev_allows_default_secrets() -> None:
    cfg = Settings(_env_file=None)
    assert cfg.jwt_secret.startswith("dev_secret")
    assert cfg.default_language == "ru"


def test_prod_rejects_default_jwt_secret() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        _settings(app_env="prod", jwt_secret="dev_secret_change_me")


def test_prod_rejects_auto_verify_emails() -> None:
    with pytest.raises(ValidationError, match="AUTH_AUTO_VERIFY_EMAILS"):
        _settings(
            app_env="prod",
            jwt_secret=_GOOD_SECRET,
            auth_auto_verify_emails=True,
        )


def test_test_env_allows_auto_verify_emails() -> None:
    cfg = Settings(
        _env_file=None,
        app_env="test",
        auth_auto_verify_emails=True,
    )
    assert cfg.auth_auto_verify_emails is True


def test_prod_rejects_placeholder_jwt_secret() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        _settings(
            app_env="production",
            jwt_secret="change_me_in_prod_min_32_chars",
        )


def test_prod_rejects_short_jwt_secret() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        _settings(app_env="prod", jwt_secret="x" * 31)


def test_prod_rejects_dev_admin_key() -> None:
    with pytest.raises(ValidationError, match="ADMIN_API_KEY"):
        _settings(
            app_env="prod",
            jwt_secret=_GOOD_SECRET,
            admin_api_key="dev-admin-token",
        )


def test_prod_rejects_insecure_auth_cookie() -> None:
    """KI-065: refresh-cookie без Secure в prod — утечка токена по HTTP."""
    with pytest.raises(ValidationError, match="AUTH_COOKIE_SECURE"):
        _settings(
            app_env="prod",
            jwt_secret=_GOOD_SECRET,
            auth_cookie_secure=False,
        )


def test_prod_rejects_dev_postgres_password() -> None:
    """KI-065: compose-дефолт не должен доживать до production."""
    with pytest.raises(ValidationError, match="POSTGRES_PASSWORD"):
        _settings(
            app_env="prod",
            jwt_secret=_GOOD_SECRET,
            postgres_password="chess_dev_password",
        )


def test_prod_rejects_short_postgres_password() -> None:
    with pytest.raises(ValidationError, match="POSTGRES_PASSWORD"):
        _settings(
            app_env="prod",
            jwt_secret=_GOOD_SECRET,
            postgres_password="short",
        )


def test_prod_accepts_real_secrets() -> None:
    cfg = _settings(
        app_env="prod",
        jwt_secret=_GOOD_SECRET,
        admin_api_key="real-admin-token-value",
    )
    assert cfg.app_env == "prod"


def test_prod_allows_empty_admin_key() -> None:
    """ADMIN_API_KEY опционален: без него admin-API просто закрыт."""
    cfg = _settings(app_env="prod", jwt_secret=_GOOD_SECRET, admin_api_key=None)
    assert cfg.admin_api_key is None


def test_cors_wildcard_is_rejected() -> None:
    with pytest.raises(ValidationError, match="CORS_ORIGINS"):
        Settings(_env_file=None, cors_origins="*")


def test_cors_explicit_list_is_allowed() -> None:
    cfg = Settings(
        _env_file=None,
        cors_origins="https://a.example.com, https://b.example.com",
    )
    assert cfg.cors_origin_list == [
        "https://a.example.com",
        "https://b.example.com",
    ]


def test_default_language_rejects_unknown_value() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, default_language="de")
