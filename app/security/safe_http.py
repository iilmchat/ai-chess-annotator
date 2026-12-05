"""SSRF-защита исходящих HTTP-запросов (KI-063, RULES §7.4).

Любой исходящий запрос (LLM, embeddings, webhooks) проходит через
`create_safe_async_client`: он резолвит хост, проверяет **все** полученные
адреса и подключается к уже проверенному IP (DNS pinning), а не к имени.
Так исключается DNS-rebinding: повторный резолв между проверкой и
соединением не может подменить адрес.

Разрешены только глобальные (публичные) адреса. Локальные бэкенды
(LM Studio, SSH-туннель) попадают в allowlist явно —
`OUTBOUND_ALLOWED_HOSTS`; список по умолчанию покрывает документированные
варианты dev/prod (loopback и docker-host).

Почему свой транспорт, а не проверка перед `client.post`: `httpx` сам
резолвит имя при установке соединения. Проверка только в вызывающем коде
оставляла бы окно TOCTOU, поэтому валидация и подключение объединены в
одном вызове транспорта.
"""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from collections.abc import Awaitable, Callable, Iterable, Sequence
from typing import Any

import httpx

__all__ = [
    "DEFAULT_ALLOWED_HOSTS",
    "SafeAsyncHTTPTransport",
    "UnsafeOutboundRequestError",
    "create_safe_async_client",
    "parse_allowed_hosts",
    "resolve_and_validate",
]

#: Документированные локальные адреса: dev-LM Studio, docker-host на VPS
#: (обратный SSH-туннель, `DEPLOYMENT_GPU_TUNNEL.md`), `host.docker.internal`
#: из `docker-compose.prod.yml`.
DEFAULT_ALLOWED_HOSTS: tuple[str, ...] = (
    "127.0.0.1",
    "localhost",
    "::1",
    "172.17.0.1",
    "host.docker.internal",
)

#: Резолвер: `(host, port) -> адреса`. Вынесен, чтобы тесты не ходили в DNS.
Resolver = Callable[[str, int], Awaitable[Sequence[str]]]


class UnsafeOutboundRequestError(httpx.ConnectError):
    """Адрес запрещён политикой исходящих запросов (SSRF-защита)."""


def _normalize_host(host: str) -> str:
    """Привести имя/IP к виду для сравнения: без скобок IPv6, регистра, точки."""
    return host.strip().strip("[]").rstrip(".").lower()


def parse_allowed_hosts(
    raw: str | Iterable[str] | None,
) -> frozenset[str]:
    """Разобрать allowlist из строки (через запятую) или коллекции."""
    if raw is None:
        return frozenset()
    items: Iterable[str] = raw.split(",") if isinstance(raw, str) else raw
    return frozenset(
        normalized
        for item in items
        if (normalized := _normalize_host(str(item)))
    )


def _ip_literal(host: str) -> str | None:
    """Вернуть нормализованный IP, если `host` — литерал, иначе ``None``."""
    try:
        return str(ipaddress.ip_address(host.split("%")[0]))
    except ValueError:
        return None


async def _default_resolver(host: str, port: int) -> Sequence[str]:
    """Системный DNS: все адреса хоста без кэширования между запросами."""
    loop = asyncio.get_running_loop()
    infos = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    addresses: list[str] = []
    seen: set[str] = set()
    for info in infos:
        address = str(info[4][0])
        if address not in seen:
            seen.add(address)
            addresses.append(address)
    return tuple(addresses)


def _is_public(address: str) -> bool:
    """True для глобально маршрутизируемого адреса (не private/loopback/…)."""
    try:
        ip = ipaddress.ip_address(address.split("%")[0])
    except ValueError:
        return False
    return ip.is_global


async def resolve_and_validate(
    host: str,
    port: int,
    allowed_hosts: Iterable[str] | None = None,
    *,
    resolver: Resolver | None = None,
) -> tuple[str, ...]:
    """Проверить все адреса хоста и вернуть те, к которым можно подключаться.

    Проверка «все адреса» важна: DNS может вернуть и публичный, и приватный
    адрес — выбирать «безопасный» из смешанного ответа нельзя, иначе
    атакующий получит приватный адрес при повторном резолве.

    Raises:
        UnsafeOutboundRequestError: имя не резолвится либо хотя бы один
            адрес не является публичным и не входит в allowlist.
    """
    allowed = parse_allowed_hosts(
        DEFAULT_ALLOWED_HOSTS if allowed_hosts is None else allowed_hosts
    )
    normalized = _normalize_host(host)
    if not normalized:
        raise UnsafeOutboundRequestError("исходящий запрос без хоста")

    literal = _ip_literal(normalized)
    if literal is not None:
        addresses: tuple[str, ...] = (literal,)
    else:
        try:
            addresses = tuple(await (resolver or _default_resolver)(normalized, port))
        except OSError as exc:
            raise UnsafeOutboundRequestError(
                f"исходящий запрос: не удалось разрешить {normalized}: {exc}"
            ) from exc

    if not addresses:
        raise UnsafeOutboundRequestError(
            f"исходящий запрос: {normalized} не имеет адресов"
        )

    # Доверенный хост: оператор явно разрешил локальный бэкенд.
    if normalized in allowed:
        return addresses

    safe: list[str] = []
    blocked: list[str] = []
    for address in addresses:
        if _is_public(address) or _normalize_host(address) in allowed:
            safe.append(address)
        else:
            blocked.append(address)
    if blocked:
        raise UnsafeOutboundRequestError(
            f"исходящий запрос на {normalized} запрещён: "
            f"приватный/локальный адрес {', '.join(blocked)} "
            "(добавьте хост в OUTBOUND_ALLOWED_HOSTS, если это доверенный "
            "локальный бэкенд)"
        )
    return tuple(safe)


class SafeAsyncHTTPTransport(httpx.AsyncHTTPTransport):
    """`httpx`-транспорт с проверкой адресов и DNS pinning.

    Проверяет URL на каждом запросе (включая редиректы, если клиент их
    включает), затем подменяет хост в URL на проверенный IP и сохраняет
    исходные `Host` и SNI — TLS-сертификат по-прежнему проверяется для
    настоящего имени.
    """

    def __init__(
        self,
        *,
        allowed_hosts: Iterable[str] | None = None,
        resolver: Resolver | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._allowed_hosts = parse_allowed_hosts(
            DEFAULT_ALLOWED_HOSTS if allowed_hosts is None else allowed_hosts
        )
        self._resolver = resolver

    async def handle_async_request(
        self, request: httpx.Request
    ) -> httpx.Response:
        url = request.url
        host = url.host
        if not host:
            raise UnsafeOutboundRequestError("исходящий запрос без хоста")

        port = url.port or (443 if url.scheme == "https" else 80)
        addresses = await resolve_and_validate(
            host,
            port,
            self._allowed_hosts,
            resolver=self._resolver,
        )

        # DNS pinning: соединение идёт на проверенный IP, Host/SNI — исходные.
        original_host = host
        original_port = url.port
        request.url = url.copy_with(host=addresses[0])
        request.headers["host"] = (
            original_host
            if original_port is None
            else f"{original_host}:{original_port}"
        )
        request.extensions["sni_hostname"] = original_host
        return await super().handle_async_request(request)


def create_safe_async_client(
    *,
    timeout: httpx.Timeout | float | None = None,
    allowed_hosts: Iterable[str] | None = None,
    resolver: Resolver | None = None,
) -> httpx.AsyncClient:
    """Создать `httpx.AsyncClient` с SSRF-защитой (KI-063).

    `trust_env=False` намеренно: иначе прокси из окружения создал бы
    собственный транспорт в обход проверки. Если прокси действительно
    нужен, его следует задать явно через `SafeAsyncHTTPTransport`.
    """
    if allowed_hosts is None:
        # Импорт внутри функции: `app.config` не должен зависеть от security.
        from app.config import get_settings

        allowed_hosts = get_settings().outbound_allowed_hosts_list
    transport = SafeAsyncHTTPTransport(
        allowed_hosts=allowed_hosts, resolver=resolver
    )
    return httpx.AsyncClient(
        timeout=timeout, transport=transport, trust_env=False
    )
