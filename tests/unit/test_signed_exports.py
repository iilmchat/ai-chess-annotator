"""Подписанные ссылки на экспорт: TTL, scope, подмена ресурса (T-139/KI-057)."""

from __future__ import annotations

from urllib.parse import unquote

import pytest
from itsdangerous import URLSafeSerializer

from app.config import Settings
from app.errors import ExportLinkInvalidError
from app.signed_exports import (
    EXPORT_LINK_SCOPE,
    sign_export_link,
    verify_export_link,
)


def _settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        jwt_secret="signed-links-test-secret-0123456789",
        export_link_ttl_min=15,
        api_prefix="/v1",
    )


def test_valid_link_roundtrip() -> None:
    settings = _settings()
    url = sign_export_link(
        kind="gdpr", resource="gdpr-42-0123456789abcdef0123456789abcdef.zip",
        settings=settings, now=1_000_000,
    )
    assert url.startswith("/v1/users/me/export/download?token=")
    claims = verify_export_link(
        unquote(url.split("token=", 1)[1]), settings=settings, now=1_000_001
    )
    assert claims.kind == "gdpr"
    assert claims.scope == EXPORT_LINK_SCOPE
    assert claims.user_id == 42


def test_expired_link_rejected() -> None:
    settings = _settings()
    url = sign_export_link(
        kind="dataset", resource="7", settings=settings, now=1_000_000
    )
    token = unquote(url.split("token=", 1)[1])
    assert verify_export_link(
        token, settings=settings, now=1_000_000 + 15 * 60
    ).resource == "7"
    with pytest.raises(ExportLinkInvalidError):
        verify_export_link(token, settings=settings, now=1_000_000 + 15 * 60 + 1)


def test_foreign_scope_rejected() -> None:
    settings = _settings()
    token = URLSafeSerializer(
        settings.jwt_secret, salt="export-link-v1"
    ).dumps(
        {
            "v": 1,
            "scope": "admin-session",
            "kind": "dataset",
            "resource": "7",
            "iat": 1_000_000,
        }
    )
    with pytest.raises(ExportLinkInvalidError):
        verify_export_link(token, settings=settings, now=1_000_001)


def test_wrong_kind_and_tampered_token_rejected() -> None:
    settings = _settings()
    url = sign_export_link(
        kind="gdpr", resource="gdpr-1-0123456789abcdef0123456789abcdef.zip",
        settings=settings, now=1_000_000,
    )
    token = unquote(url.split("token=", 1)[1])
    with pytest.raises(ExportLinkInvalidError):
        verify_export_link(
            token, settings=settings, now=1_000_001, expected_kind="dataset"
        )
    with pytest.raises(ExportLinkInvalidError):
        verify_export_link(token + "tampered", settings=settings, now=1_000_001)


def test_bad_gdpr_resource_rejected() -> None:
    settings = _settings()
    token = URLSafeSerializer(
        settings.jwt_secret, salt="export-link-v1"
    ).dumps(
        {
            "v": 1,
            "scope": EXPORT_LINK_SCOPE,
            "kind": "gdpr",
            "resource": "../../etc/passwd",
            "iat": 1_000_000,
        }
    )
    claims = verify_export_link(token, settings=settings, now=1_000_001)
    with pytest.raises(ExportLinkInvalidError):
        _ = claims.user_id
