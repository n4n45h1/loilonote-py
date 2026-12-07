"""Screen resource operations."""

from __future__ import annotations

from collections.abc import Mapping

from .._internal.client import APIClient
from ..models import Identifier, JSONValue, Upload
from ._common import _provided


class Screen:
    def __init__(self, api: APIClient) -> None:
        self._api = api

    def state(self, course_id: Identifier) -> JSONValue:
        """GET /courses/{course_id}/screen_sharing."""
        return self._api.get_screen_sharing_state(course_id=course_id)

    def readiness(self, course_id: Identifier, session_id: Identifier) -> JSONValue:
        """GET /courses/{course_id}/screen_sharing/{session_id}/ready."""
        return self._api.get_screen_sharing_readiness(
            course_id=course_id,
            session_id=session_id,
        )

    def lock(
        self,
        course_id: Identifier,
        *,
        duration: JSONValue | None = None,
    ) -> JSONValue:
        """POST /courses/{course_id}/lock_screen."""
        options = _provided(
            duration=duration,
        )
        return self._api.lock_screen(course_id=course_id, **options)

    def unlock(self, course_id: Identifier) -> JSONValue:
        """POST /courses/{course_id}/unlock_screen."""
        return self._api.unlock_screen(course_id=course_id)

    def set_tunnel_enabled(
        self,
        course_id: Identifier,
        *,
        enabled: bool,
        duration: JSONValue | None = None,
        autolock_tunnel_at: JSONValue | None = None,
    ) -> JSONValue:
        """POST /courses/{course_id}/tunnel_enabled."""
        options = _provided(
            duration=duration,
            autolock_tunnel_at=autolock_tunnel_at,
        )
        return self._api.set_tunnel_enabled(
            course_id=course_id,
            enabled=enabled,
            **options,
        )

    def start(
        self,
        course_id: Identifier,
        *,
        payload: Mapping[str, JSONValue],
    ) -> JSONValue:
        """POST /courses/{course_id}/screen_sharing."""
        return self._api.start_screen_sharing(course_id=course_id, payload=payload)

    def upload_document(
        self,
        course_id: Identifier,
        *,
        assets: JSONValue,
        page_count: int,
        data: Upload | bytes,
    ) -> JSONValue:
        """POST /courses/{course_id}/screen_sharing/documents."""
        return self._api.upload_screen_sharing_document(
            course_id=course_id,
            assets=assets,
            page_count=page_count,
            data=data,
        )

    def update(
        self,
        course_id: Identifier,
        session_id: Identifier,
        *,
        payload: Mapping[str, JSONValue],
    ) -> JSONValue:
        """PATCH /courses/{course_id}/screen_sharing/{session_id}."""
        return self._api.update_screen_sharing(
            course_id=course_id,
            session_id=session_id,
            payload=payload,
        )

    def set_ready(
        self,
        course_id: Identifier,
        session_id: Identifier,
        *,
        state: bool,
    ) -> JSONValue:
        """POST /courses/{course_id}/screen_sharing/{session_id}/ready."""
        return self._api.set_screen_sharing_ready(
            course_id=course_id,
            session_id=session_id,
            state=state,
        )

    def keep_alive(
        self,
        course_id: Identifier,
        session_id: Identifier,
        *,
        expiration: JSONValue,
    ) -> JSONValue:
        """POST /courses/{course_id}/screen_sharing/{session_id}/keepalive."""
        return self._api.keep_screen_sharing_alive(
            course_id=course_id,
            session_id=session_id,
            expiration=expiration,
        )

    def stop(self, course_id: Identifier, session_id: Identifier) -> JSONValue:
        """DELETE /courses/{course_id}/screen_sharing/{session_id}."""
        return self._api.stop_screen_sharing(course_id=course_id, session_id=session_id)
