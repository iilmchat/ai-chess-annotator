"""KI-064: доверие к `X-Forwarded-For` и `X-User-Id` (аудит/лимиты).

Заголовки подделываются клиентом. XFF учитывается только при
``TRUST_FORWARDED_FOR=true``, идентичность актора берётся из проверенной
сессии/JWT, а не из ``X-User-Id``.
"""

from __future__ import annotations

from types import SimpleNamespace

from starlette.applications import Starlette
from starlette.requests import Request

from app.audit import actor_from_request, client_ip
from app.config import Settings


def _request(
    *,
    headers: list[tuple[bytes, bytes]] | None = None,
    client: tuple[str, int] | None = ("203.0.113.9", 5000),
    trust_forwarded_for: bool = False,
    state_user: SimpleNamespace | None = None,
    admin_user: SimpleNamespace | None = None,
) -> Request:
    app = Starlette()
    app.state.settings = Settings(
        _env_file=None, trust_forwarded_for=trust_forwarded_for
    )
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": "/",
        "raw_path": b"/",
        "query_string": b"",
        "headers": headers or [],
        "client": client,
        "server": ("testserver", 80),
        "app": app,
    }
    request = Request(scope)
    if state_user is not None:
        request.state.user = state_user
    if admin_user is not None:
        request.state.admin_user = admin_user
    return request


def test_xff_ignored_by_default() -> None:
    request = _request(
        headers=[(b"x-forwarded-for", b"10.0.0.1, 192.168.0.1")]
    )

    assert client_ip(request) == "203.0.113.9"


def test_xff_used_only_when_trusted() -> None:
    request = _request(
        headers=[(b"x-forwarded-for", b"10.0.0.1, 192.168.0.1")],
        trust_forwarded_for=True,
    )

    assert client_ip(request) == "10.0.0.1"


def test_client_ip_falls_back_to_unknown() -> None:
    request = _request(client=None)

    assert client_ip(request) == "unknown"


def test_actor_uses_verified_jwt_user() -> None:
    request = _request(state_user=SimpleNamespace(id=42))

    assert actor_from_request(request) == "jwt:42"


def test_actor_ignores_x_user_id_header() -> None:
    request = _request(headers=[(b"x-user-id", b"alice")])

    assert actor_from_request(request) == "anonymous:203.0.113.9"


def test_actor_prefers_admin_session() -> None:
    request = _request(admin_user=SimpleNamespace(username="ops"))

    assert actor_from_request(request) == "admin:ops"
