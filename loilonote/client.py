from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from os import getenv
from typing import TYPE_CHECKING, Any, Mapping

import httpx

from ._operations import Operation, Operations
from ._transport import WEB, Transport
from .auth import (
    Session,
    _loilo_cookie,
    login_native,
    session_from_browser,
    session_from_cookie,
)
from .errors import APIError, AuthenticationError, ProtocolError
from .models import AppToken, Download, NoteHeaders, Upload

if TYPE_CHECKING:
    from .resources import Assignments, Courses, Materials, Notes

_LANGUAGE = {
    "ja-JP": "ja",
    "ja-Hira": "ja-Hira",
    "zh-Hans": "zh-cn",
    "zh-Hant": "zh-tw",
    "th-TH": "th-TH",
    "id-ID": "id-ID",
}


class LoiLoNote(Operations):
    """Synchronous client. Use as a context manager to close its transport."""

    def __init__(
        self,
        session: Session,
        *,
        timeout: float = 15.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._transport = Transport(transport, timeout)
        self._session = session
        self._app_tokens: dict[str, AppToken] = {}

    @property
    def courses(self) -> Courses:
        from .resources import Courses

        return Courses(self)

    @property
    def notes(self) -> Notes:
        from .resources import Notes

        return Notes(self)

    @property
    def materials(self) -> Materials:
        from .resources import Materials

        return Materials(self)

    @property
    def assignments(self) -> Assignments:
        from .resources import Assignments

        return Assignments(self)

    @classmethod
    def from_browser(
        cls, cdp_url: str = "http://localhost:9222", *, timeout: float = 15.0
    ) -> LoiLoNote:
        """Connect to a local Chrome where the user already signed in to LoiLoNote."""
        return cls(session_from_browser(cdp_url, timeout=timeout), timeout=timeout)

    @classmethod
    def from_cookies(
        cls,
        cookies: str | Mapping[str, str] | list[dict[str, object]] | None = None,
        *,
        timeout: float = 15.0,
        transport: httpx.BaseTransport | None = None,
    ) -> LoiLoNote:
        """Use an explicitly supplied LoiLo cookie, or LOILO_COOKIE if omitted."""
        if cookies is None:
            cookies = getenv("LOILO_COOKIE", "")
        session = Session(cookie=_loilo_cookie(cookies))
        return cls(session, timeout=timeout, transport=transport)

    @classmethod
    def from_native_login(
        cls,
        school_id: str,
        user_id: str,
        password: str,
        *,
        timeout: float = 15.0,
        transport: httpx.BaseTransport | None = None,
    ) -> LoiLoNote:
        """Use the native school-ID login. Not live verified; does not support SSO passwords."""
        with_transport = Transport(transport, timeout)
        try:
            session = login_native(school_id, user_id, password, with_transport)
        finally:
            if transport is None:
                with_transport.close()
        return cls(session, timeout=timeout, transport=transport)

    def __enter__(self) -> LoiLoNote:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        self._app_tokens.clear()
        self._transport.close()

    def _active_session(self) -> Session:
        if not self._session.auth_token:
            assert self._session.cookie
            bootstrapped = session_from_cookie(self._session.cookie, self._transport)
            self._session = replace(
                bootstrapped,
                app_endpoints={
                    **bootstrapped.app_endpoints,
                    **self._session.app_endpoints,
                },
            )
        return self._session

    def _app_origin(self, app_id: str) -> str:
        try:
            return self._active_session().app_endpoints[app_id]
        except KeyError:
            raise AuthenticationError(
                "The LoiLo session does not advertise the requested service"
            ) from None

    def authenticate_app(self, app_id: str) -> AppToken:
        """Issue an in-memory app token. Verified for the search service only."""
        session = self._active_session()
        response = self._transport.checked(
            "POST /api/apps/authenticate",
            "POST",
            session.api_origin + "/api/apps/authenticate",
            data={"app_id": app_id, "auth_token": session.auth_token},
        )
        raw = self._decode(response, "json")
        if not isinstance(raw, dict) or not all(
            isinstance(raw.get(key), str) and raw[key]
            for key in ("app_token", "expired_at")
        ):
            raise ProtocolError("Invalid LoiLo app token response")
        token = AppToken(raw["app_token"], raw["expired_at"])
        self._app_tokens[app_id] = token
        return token

    def _get_app_token(self, app_id: str) -> str:
        token = self._app_tokens.get(app_id)
        if token is not None:
            try:
                expiry = datetime.fromisoformat(token.expired_at.replace("Z", "+00:00"))
                if expiry > datetime.now(timezone.utc) + timedelta(seconds=30):
                    return token.app_token
            except (TypeError, ValueError):
                pass
        return self.authenticate_app(app_id).app_token

    def _execute(
        self,
        operation: Operation[Any],
        path: str,
        params: dict[str, Any],
        payload: Any,
        content_type: str | None,
    ) -> Any:
        response_type = operation.response
        headers = {}
        options = {}
        service = operation.service
        if service == "web":
            if not self._session.cookie:
                raise AuthenticationError(
                    "This operation needs a LoiLo Web session cookie"
                )
            origin = WEB
            headers["Cookie"] = self._session.cookie
        elif service == "core":
            session = self._active_session()
            origin = session.api_origin
            if operation.encoding in {"form", "json", "multipart"}:
                payload["auth_token"] = session.auth_token
            else:
                params["auth_token"] = session.auth_token
        else:
            origin = self._app_origin(service)
            token = self._get_app_token(service)
            if service == "loilonote-share":
                params["appToken"] = token
            else:
                headers.update(
                    {
                        "x-loilo-app-token": token,
                        "x-loilo-lns-endpoint": self._active_session().api_origin,
                        "x-loilo-language-type": _LANGUAGE.get(
                            self._session.locale, "en"
                        ),
                    }
                )
                if service == "loilonote-attendance":
                    headers["Content-Type"] = "application/json; charset=UTF-8"

        if operation.encoding == "json":
            options["json"] = payload
        elif operation.encoding == "form":
            options["data"] = payload
        elif operation.encoding == "multipart":
            files = []
            for key, value in payload.items():
                if isinstance(value, Upload):
                    part = (value.filename, value.content, value.content_type)
                elif isinstance(value, bytes):
                    part = (key, value, "application/octet-stream")
                else:
                    part = (None, str(value))
                files.append((key, part))
            options["files"] = files
        elif operation.encoding == "raw":
            headers["Content-Type"] = content_type or "application/octet-stream"
            options["content"] = payload
        try:
            response = self._transport.checked(
                f"{operation.method} {operation.route}",
                operation.method,
                origin + path,
                params=params,
                headers=headers,
                download=response_type.startswith(("bytes", "download")),
                **options,
            )
        except APIError as error:
            if response_type == "optional_json" and error.status_code == 404:
                return None
            raise
        return self._decode(response, response_type)

    @staticmethod
    def _decode(response: httpx.Response, response_type: str) -> Any:
        if response_type == "bytes":
            return response.content
        if response_type == "note_headers":
            try:

                def int_header(key: str) -> int | None:
                    value = response.headers.get(key)
                    return int(value) if value is not None else None

                return NoteHeaders(
                    int_header("loilo-note-version"),
                    int_header("loilo-note-author"),
                    response.headers.get("loilo-note-last-device"),
                )
            except ValueError:
                raise ProtocolError("Invalid LoiLo note headers") from None
        if response_type.startswith("download"):
            _, _, revision_key = response_type.partition(":")
            revision = (
                response.request.url.params.get(revision_key) if revision_key else None
            )
            if revision_key and revision is None:
                raise ProtocolError("The LoiLo download is missing its revision")
            return Download(
                response.content,
                revision,
                response.headers.get("Loilo-Note-Next-Page-Key"),
            )
        if response.status_code == 204 and response_type in {"json", "optional_json"}:
            return None
        try:
            data = response.json()
            if response_type == "reply_v2" and response.status_code != 202:
                return "ok"
            return data[response_type[4:]] if response_type.startswith("key:") else data
        except (ValueError, KeyError, TypeError):
            raise ProtocolError("Invalid LoiLo JSON response") from None

    def search_notes(
        self, text_query: str, *, timeout: float = 15.0
    ) -> list[dict[str, Any]]:
        """Search notes by text. Live read verified for one account."""
        from ._realtime import search

        return search(self, text_query, materials=False, timeout=timeout)

    def search_materials(
        self, text_query: str, *, timeout: float = 15.0
    ) -> dict[str, Any]:
        """Search material boxes by text. Live read verified for one account."""
        from ._realtime import search

        return search(self, text_query, materials=True, timeout=timeout)

    def connect_notifications(self, *, timeout: float = 15.0):
        """Open a push WebSocket as a context manager. Connection verified; event delivery unverified."""
        from ._realtime import connect_notifications

        return connect_notifications(self, timeout=timeout)

    def connect_share(self, scope: str, **room: int | str):
        """Open a Socket.IO share connection; use as a context manager. Not live verified."""
        from ._realtime import connect_share

        return connect_share(self, scope, room)

    @property
    def app_endpoints(self) -> Mapping[str, str]:
        """First-party auxiliary service origins advertised by this session."""
        return self._active_session().app_endpoints
