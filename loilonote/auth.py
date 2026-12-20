from base64 import b64decode
from dataclasses import dataclass, field
from html.parser import HTMLParser
from ipaddress import ip_address
from json import loads
from re import fullmatch, match, sub
from shlex import split as split_shell
from types import MappingProxyType
from typing import Mapping
from urllib.parse import unquote, urljoin, urlsplit

import httpx

from ._internal.transport import CORE, WEB, Transport, first_party_origin
from .exceptions import AuthenticationError, ProtocolError, SessionExpiredError

_BOOTSTRAP = WEB + "/_/"
_SESSION_COOKIE = "connect.sid"


@dataclass(frozen=True, slots=True, repr=False)
class Session:
    """An in-memory LoiLo session. Pass a Cookie header or an API token."""

    auth_token: str | None = None
    cookie: str | None = None
    api_origin: str = CORE
    app_endpoints: Mapping[str, str] = field(default_factory=dict)
    locale: str = "ja-JP"
    user_id: int | None = None
    username: str | None = None

    def __post_init__(self) -> None:
        if not (self.auth_token or self.cookie):
            raise AuthenticationError(
                "A LoiLo auth token or session cookie is required"
            )
        object.__setattr__(self, "api_origin", first_party_origin(self.api_origin))
        endpoints = {
            key: first_party_origin(value) for key, value in self.app_endpoints.items()
        }
        object.__setattr__(self, "app_endpoints", MappingProxyType(endpoints))


class _Page(HTMLParser):
    def __init__(self, body: str) -> None:
        super().__init__()
        self.initial_state: str | None = None
        self._in_login = False
        self.form: dict[str, str] = {}
        self.feed(body)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        data = dict(attrs)
        if data.get("id") == "initial-state":
            self.initial_state = data.get("data-json")
        if tag == "form":
            self._in_login = (
                data.get("action") == "/login/auth"
                and (data.get("method") or "").lower() == "post"
            )
        if (
            tag == "input"
            and self._in_login
            and data.get("name") in {"_csrf", "back_to"}
        ):
            self.form[data["name"] or ""] = data.get("value") or ""

    def handle_endtag(self, tag: str) -> None:
        if tag == "form":
            self._in_login = False


def _session_from_html(body: str, cookie: str | None) -> Session:
    encoded = _Page(body).initial_state
    if not encoded:
        raise AuthenticationError("No signed-in LoiLo page was returned")
    try:
        state = loads(
            unquote(b64decode(encoded, validate=True).decode("ascii"), errors="strict")
        )
        token = state["authToken"]
        if not isinstance(token, str) or not token:
            raise ValueError
        api_origin = state.get("lnsEndpoint") or WEB
        endpoints = {}
        for app in state.get("userInfo", {}).get("app_endpoints", []):
            value = app.get("endpoint")
            if not app.get("app_id") or not value:
                continue
            try:
                endpoints[app["app_id"]] = first_party_origin(
                    value if "://" in value else "https://" + value
                )
            except ValueError:
                continue
        info = state.get("userInfo") or {}
        user_id = info.get("user_id")
        try:
            user_id = int(user_id) if user_id is not None else None
        except (TypeError, ValueError):
            user_id = None
        username = info.get("username")
        if not isinstance(username, str) or not username.strip():
            username = None
        return Session(
            token,
            cookie,
            api_origin,
            endpoints,
            state.get("locale") or "ja-JP",
            user_id,
            username,
        )
    except (AttributeError, KeyError, TypeError, ValueError):
        raise ProtocolError("The LoiLo initial state could not be decoded") from None


def _cookie_header_values(cookies: str) -> list[str]:
    if "\r" in cookies or "\n" in cookies:
        raise AuthenticationError("Expected a single Cookie header")
    name, colon, value = cookies.partition(":")
    if colon and name.strip().lower() == "cookie":
        cookies = value
    values = []
    for part in cookies.split(";"):
        if not part.strip():
            continue
        name, sep, value = part.strip().partition("=")
        if not sep or not fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name):
            raise AuthenticationError("Expected a Cookie header or cookie mapping")
        if name == _SESSION_COOKIE:
            values.append(value)
    return values


def _curl_cookie_values(cookies: str) -> list[str]:
    try:
        args = split_shell(sub(r"\\\r?\n", "", cookies))
        url = urlsplit(args[1])
    except (IndexError, ValueError):
        raise AuthenticationError("Invalid Copy as cURL text") from None
    if url.scheme != "https" or url.netloc != "loilonote.app":
        raise AuthenticationError("Expected Copy as cURL for https://loilonote.app")
    values = []
    options = iter(args[2:])
    for option in options:
        flag, sep, value = option.partition("=")
        if flag not in {"-H", "--header", "-b", "--cookie"}:
            continue
        if not sep:
            value = next(options, "")
        if flag in {"-H", "--header"} and value.partition(":")[0].lower() != "cookie":
            continue
        values.extend(_cookie_header_values(value))
    return values


def _json_cookie_values(cookies: object) -> list[object]:
    if not isinstance(cookies, list) or not all(
        isinstance(row, dict) for row in cookies
    ):
        raise AuthenticationError("Expected a Cookie-Editor JSON array")
    return [
        row.get("value")
        for row in cookies
        if row.get("domain") in ("loilonote.app", ".loilonote.app")
        and row.get("path") == "/"
        and row.get("name") == _SESSION_COOKIE
    ]


def _netscape_cookie_values(cookies: str) -> list[str]:
    values = []
    for line in cookies.splitlines():
        line = line.removeprefix("#HttpOnly_")
        if not line or line.startswith("#"):
            continue
        fields = line.split("\t")
        if len(fields) != 7:
            raise AuthenticationError("Invalid Netscape cookies.txt data")
        domain, _, path, _, _, name, value = fields
        if (
            domain in ("loilonote.app", ".loilonote.app")
            and path == "/"
            and name == _SESSION_COOKIE
        ):
            values.append(value)
    return values


def _loilo_cookie(cookies: str | Mapping[str, str] | list[dict[str, object]]) -> str:
    values: list[object]
    if isinstance(cookies, Mapping):
        values = [cookies[_SESSION_COOKIE]] if _SESSION_COOKIE in cookies else []
    elif isinstance(cookies, list):
        values = _json_cookie_values(cookies)
    else:
        text = cookies.lstrip()
        if match(r"curl(?:\s|$)", text):
            values = list(_curl_cookie_values(text))
        elif text.startswith("["):
            try:
                records = loads(text)
            except ValueError:
                raise AuthenticationError("Invalid Cookie-Editor JSON") from None
            values = _json_cookie_values(records)
        elif text.startswith("#") or text.split("\n", 1)[0].count("\t") == 6:
            values = list(_netscape_cookie_values(text))
        else:
            values = list(_cookie_header_values(cookies))
    if not values:
        raise AuthenticationError(f"Missing LoiLo cookie: {_SESSION_COOKIE}")
    if (
        len(values) != 1
        or not isinstance(values[0], str)
        or not fullmatch(r"[\x21\x23-\x2b\x2d-\x3a\x3c-\x5b\x5d-\x7e]+", values[0])
    ):
        raise AuthenticationError(
            f"Invalid or duplicate LoiLo cookie: {_SESSION_COOKIE}"
        )
    return f"{_SESSION_COOKIE}={values[0]}"


def session_from_cookie(cookie: str, transport: Transport) -> Session:
    response = transport.send(
        "session bootstrap", "GET", _BOOTSTRAP, headers={"Cookie": cookie}
    )
    is_login = False
    if response.is_redirect:
        try:
            location = urlsplit(urljoin(_BOOTSTRAP, response.headers["location"]))
        except (KeyError, ValueError):
            raise ProtocolError("Invalid LoiLo session bootstrap redirect") from None
        is_login = (
            location.scheme == "https"
            and location.netloc == "loilonote.app"
            and location.path in {"/login", "/login/"}
        )
    if is_login or response.status_code == 401:
        raise SessionExpiredError(
            "LoiLo requires a new login; supply a current connect.sid cookie"
        )
    if response.status_code != 200:
        raise AuthenticationError("The LoiLo session cookie was not accepted")
    return _session_from_html(response.text, cookie)


def _cookie_header(cookies: httpx.Cookies) -> str | None:
    request = httpx.Request("GET", _BOOTSTRAP)
    cookies.set_cookie_header(request)
    value = request.headers.get("cookie", "")
    return next(
        (
            item
            for part in value.split(";")
            if (item := part.strip()).startswith(_SESSION_COOKIE + "=")
        ),
        None,
    )


def login_native(
    school_id: str, user_id: str, password: str, transport: Transport
) -> Session:
    """Use only the native LoiLo school-ID form, not an SSO provider."""
    cookies = httpx.Cookies()
    page = transport.send("native login form", "GET", WEB + "/login/lns?backTo=%2F")
    if page.status_code != 200:
        raise AuthenticationError("The native LoiLo login form is unavailable")
    cookies.extract_cookies(page)
    fields = _Page(page.text).form
    cookie = _cookie_header(cookies)
    if not cookie or not fields.get("_csrf"):
        raise ProtocolError("Native LoiLo login form or cookie is missing")
    signed_in = transport.send(
        "native login",
        "POST",
        WEB + "/login/auth",
        data={
            **fields,
            "school_code": school_id,
            "user": user_id,
            "password": password,
        },
        headers={
            "Cookie": cookie,
            "Origin": WEB,
            "Referer": WEB + "/login/lns?backTo=%2F",
        },
    )
    cookies.extract_cookies(signed_in)
    cookie = _cookie_header(cookies)
    if not cookie:
        raise AuthenticationError("Native LoiLo login did not establish a session")
    if signed_in.status_code == 200:
        return _session_from_html(signed_in.text, cookie)
    if signed_in.status_code in {302, 303}:
        location = urlsplit(urljoin(WEB + "/", signed_in.headers.get("location", "")))
        if (
            location.scheme == "https"
            and location.netloc == "loilonote.app"
            and location.path in {"/", "/_/"}
        ):
            return session_from_cookie(cookie, transport)
    raise AuthenticationError("Native LoiLo login was not accepted")


def _local_cdp(url: str) -> bool:
    try:
        parsed = urlsplit(url)
        host = parsed.hostname or ""
        if (
            parsed.scheme not in {"http", "ws"}
            or parsed.username is not None
            or parsed.password is not None
        ):
            return False
        return host == "localhost" or ip_address(host).is_loopback
    except ValueError:
        return False


def session_from_browser(
    cdp_url: str = "http://localhost:9222", *, timeout: float = 15.0
) -> Session:
    """Use an explicitly selected local Chrome with one already signed-in LoiLo context."""
    if not _local_cdp(cdp_url):
        raise ValueError("The Chrome DevTools endpoint must be local")
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        raise ImportError(
            "Install loilonote-py[browser] for Chrome session access"
        ) from None

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.connect_over_cdp(
                cdp_url, timeout=timeout * 1000
            )
            contexts = [
                context
                for context in browser.contexts
                if any(page.url.startswith(_BOOTSTRAP) for page in context.pages)
            ]
            if len(contexts) != 1:
                raise AuthenticationError(
                    "Open LoiLoNote in exactly one Chrome browser context"
                )
            context = contexts[0]
            response = context.request.get(
                _BOOTSTRAP, max_redirects=0, timeout=timeout * 1000
            )
            try:
                if response.status != 200:
                    raise AuthenticationError(
                        "Sign in to LoiLoNote in Chrome before connecting"
                    )
                sid = next(
                    (
                        item["value"]
                        for item in context.cookies([_BOOTSTRAP])
                        if item["name"] == _SESSION_COOKIE
                    ),
                    None,
                )
                return _session_from_html(
                    response.text(), f"{_SESSION_COOKIE}={sid}" if sid else None
                )
            finally:
                response.dispose()
    except Error:
        raise AuthenticationError(
            "Could not read the signed-in LoiLo page from local Chrome"
        ) from None
