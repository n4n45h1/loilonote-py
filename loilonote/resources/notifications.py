"""Notifications resource operations."""

from __future__ import annotations

from contextlib import AbstractContextManager

from .._internal.client import APIClient
from .._internal.realtime import Notifications as NotificationStream
from ..models import Identifier, JSONValue
from ._common import _provided


class Notifications:
    def __init__(self, api: APIClient) -> None:
        self._api = api

    def list(self, *, course_id: Identifier | None = None) -> JSONValue:
        """GET /mobile_push."""
        options = _provided(
            course_id=course_id,
        )
        return self._api.list_mobile_pushes(**options)

    def mark_read(self, *, selection: JSONValue) -> JSONValue:
        """DELETE /mobile_push/selected."""
        return self._api.mark_mobile_pushes_read(selection=selection)

    def register(
        self,
        *,
        token: str,
        platform: str,
        attributes: JSONValue,
        lang: str,
        timezone: str,
    ) -> JSONValue:
        """POST /mobile_push/device."""
        return self._api.register_mobile_push(
            token=token,
            platform=platform,
            attributes=attributes,
            lang=lang,
            timezone=timezone,
        )

    def notify_background(self) -> JSONValue:
        """GET /status/enter_background."""
        return self._api.notify_background()

    def set_web_token(self, *, token: str) -> JSONValue:
        """POST /push-token."""
        return self._api.web_set_push_token(token=token)

    def connect(
        self, *, timeout: float = 15.0
    ) -> AbstractContextManager[NotificationStream]:
        return self._api.connect_notifications(timeout=timeout)
