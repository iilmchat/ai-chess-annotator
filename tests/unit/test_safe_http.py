"""KI-063: SSRF-защита исходящих запросов (`app.security.safe_http`).

Проверяем политику адресов (все DNS-ответы, allowlist), DNS pinning
(подключение к проверенному IP с исходными Host/SNI) и фабрику клиента.
Сеть не используется: резолвер и нижележащий транспорт подменяются.
"""

from __future__ import annotations

from collections.abc import Sequence

import httpx
import pytest

from app.security.safe_http import (
    DEFAULT_ALLOWED_HOSTS,
    SafeAsyncHTTPTransport,
    UnsafeOutboundRequestError,
    create_safe_async_client,
    parse_allowed_hosts,
    resolve_and_validate,
)


def _resolver(*addresses: str) -> object:
    async def resolve(_host: str, _port: int) -> Sequence[str]:
        return addresses

    return resolve


def test_parse_allowed_hosts_normalizes() -> None:
    parsed = parse_allowed_hosts(" 127.0.0.1, [::1],Example.COM. ,,")

    assert parsed == frozenset({"127.0.0.1", "::1", "example.com"})


async def test_public_address_is_allowed() -> None:
    addresses = await resolve_and_validate(
        "api.deepseek.com", 443, "127.0.0.1", resolver=_resolver("93.184.216.34")
    )

    assert addresses == ("93.184.216.34",)


async def test_private_address_is_blocked() -> None:
    with pytest.raises(UnsafeOutboundRequestError, match=r"10\.0\.0\.5"):
        await resolve_and_validate(
            "api.example.com", 443, "127.0.0.1", resolver=_resolver("10.0.0.5")
        )


async def test_loopback_is_blocked_for_public_host() -> None:
    with pytest.raises(UnsafeOutboundRequestError):
        await resolve_and_validate(
            "api.example.com",
            443,
            ["192.0.2.10"],
            resolver=_resolver("127.0.0.1"),
        )


async def test_mixed_dns_answer_is_rejected() -> None:
    """Один приватный адрес в ответе — весь запрос запрещён (rebinding)."""
    with pytest.raises(UnsafeOutboundRequestError, match=r"192\.168\.0\.10"):
        await resolve_and_validate(
            "api.example.com",
            443,
            "127.0.0.1",
            resolver=_resolver("93.184.216.34", "192.168.0.10"),
        )


async def test_allowlisted_host_may_resolve_to_loopback() -> None:
    addresses = await resolve_and_validate(
        "localhost",
        8034,
        DEFAULT_ALLOWED_HOSTS,
        resolver=_resolver("::1", "127.0.0.1"),
    )

    assert addresses == ("::1", "127.0.0.1")


async def test_allowlisted_ip_is_accepted() -> None:
    addresses = await resolve_and_validate(
        "tunnel.internal",
        8034,
        "172.17.0.1",
        resolver=_resolver("172.17.0.1"),
    )

    assert addresses == ("172.17.0.1",)


async def test_private_ip_literal_is_blocked_without_allowlist() -> None:
    with pytest.raises(UnsafeOutboundRequestError):
        await resolve_and_validate("10.0.0.7", 80, "127.0.0.1")


async def test_public_ip_literal_is_allowed() -> None:
    addresses = await resolve_and_validate("93.184.216.34", 80, "127.0.0.1")

    assert addresses == ("93.184.216.34",)


async def test_unresolvable_host_raises() -> None:
    async def broken(_host: str, _port: int) -> Sequence[str]:
        raise OSError("DNS недоступен")

    with pytest.raises(UnsafeOutboundRequestError, match="разрешить"):
        await resolve_and_validate(
            "api.example.com", 443, "127.0.0.1", resolver=broken
        )


async def test_transport_pins_ip_and_keeps_host_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, httpx.Request] = {}

    async def fake_send(
        _self: httpx.AsyncHTTPTransport, request: httpx.Request
    ) -> httpx.Response:
        captured["request"] = request
        return httpx.Response(200, json={"ok": True}, request=request)

    monkeypatch.setattr(
        httpx.AsyncHTTPTransport, "handle_async_request", fake_send
    )
    transport = SafeAsyncHTTPTransport(
        allowed_hosts=["localhost"], resolver=_resolver("127.0.0.1")
    )

    response = await transport.handle_async_request(
        httpx.Request("POST", "http://localhost:8034/v1/chat")
    )

    assert response.status_code == 200
    pinned = captured["request"]
    assert pinned.url.host == "127.0.0.1"
    assert pinned.headers["host"] == "localhost:8034"
    assert pinned.extensions["sni_hostname"] == "localhost"


async def test_transport_rejects_blocked_address(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fail_send(
        _self: httpx.AsyncHTTPTransport, request: httpx.Request
    ) -> httpx.Response:  # pragma: no cover - не должен вызываться
        raise AssertionError(f"запрос дошёл до сети: {request.url}")

    monkeypatch.setattr(
        httpx.AsyncHTTPTransport, "handle_async_request", fail_send
    )
    transport = SafeAsyncHTTPTransport(
        allowed_hosts=["127.0.0.1"], resolver=_resolver("10.0.0.5")
    )

    with pytest.raises(UnsafeOutboundRequestError):
        await transport.handle_async_request(
            httpx.Request("GET", "http://api.example.com/v1/chat")
        )


async def test_created_client_uses_safe_transport() -> None:
    client = create_safe_async_client(
        timeout=httpx.Timeout(1.0), allowed_hosts=["127.0.0.1"]
    )
    try:
        assert isinstance(client._transport, SafeAsyncHTTPTransport)
        # trust_env=False обязателен: иначе прокси из окружения обошёл бы
        # проверку собственным транспортом.
        assert client.trust_env is False
    finally:
        await client.aclose()
