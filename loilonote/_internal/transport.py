from urllib.parse import urljoin, urlsplit

import httpx

from ..exceptions import (
    APIError,
    ForbiddenError,
    ProtocolError,
    RateLimitError,
    TransportError,
    UnauthorizedError,
)

WEB = "https://loilonote.app"
CORE = "https://n.loilo.tv"
_ERRORS = {401: UnauthorizedError, 403: ForbiddenError, 429: RateLimitError}


def first_party_origin(value: str) -> str:
    url = urlsplit(value)
    host = url.hostname or ""
    if (
        url.scheme != "https"
        or not (
            host in {"loilonote.app", "n.loilo.tv"}
            or host.endswith((".loilonote.app", ".loilo.tv"))
        )
        or url.netloc != host
        or url.path not in ("", "/")
        or url.query
        or url.fragment
    ):
        raise ValueError("Expected a first-party LoiLo HTTPS origin")
    return f"https://{host}"


class Transport:
    def __init__(self, transport: httpx.BaseTransport | None, timeout: float) -> None:
        self._transport = (
            transport if transport is not None else httpx.HTTPTransport(trust_env=False)
        )
        self._timeout = httpx.Timeout(timeout).as_dict()

    def close(self) -> None:
        self._transport.close()

    def send(self, label: str, method: str, url: str, **options) -> httpx.Response:
        try:
            request = httpx.Request(
                method, url, extensions={"timeout": self._timeout}, **options
            )
            response = self._transport.handle_request(request)
            response.request = request
            try:
                response.read()
            finally:
                response.close()
            return response
        except (httpx.HTTPError, httpx.InvalidURL, ValueError):
            raise TransportError(f"{label}: request failed") from None

    def checked(
        self, label: str, method: str, url: str, *, download: bool = False, **options
    ) -> httpx.Response:
        response = self.send(label, method, url, **options)
        if download and method == "GET":
            for _ in range(4):
                if not response.is_redirect:
                    break
                target = urljoin(
                    str(response.request.url), response.headers.get("location", "")
                )
                parsed = urlsplit(target)
                if (
                    parsed.scheme != "https"
                    or not parsed.hostname
                    or parsed.username is not None
                    or parsed.password is not None
                    or not response.headers.get("location")
                ):
                    raise ProtocolError(f"{label}: invalid download redirect")
                # The redirect supplies its own URL; never attach cookies or the original query.
                response = self.send(label, "GET", target)
        if not response.is_success:
            error = _ERRORS.get(response.status_code, APIError)
            raise error(response.status_code, label)
        return response
