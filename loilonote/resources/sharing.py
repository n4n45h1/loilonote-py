"""Sharing resource operations."""

from __future__ import annotations

from contextlib import AbstractContextManager
from typing import Any

from .._internal.client import APIClient
from ..models import Identifier, JSONValue
from ._common import _provided


class Sharing:
    def __init__(self, api: APIClient) -> None:
        self._api = api

    def list_note_commands(
        self,
        note_id: Identifier,
        *,
        start: JSONValue | None = None,
        end: JSONValue | None = None,
        count: int | None = None,
    ) -> JSONValue:
        """GET /shared-notes/{note_id}/commands."""
        options = _provided(
            start=start,
            end=end,
            count=count,
        )
        return self._api.list_share_note_commands(note_id=note_id, **options)

    def list_document_commands(
        self,
        document_id: Identifier,
        *,
        start: JSONValue | None = None,
        end: JSONValue | None = None,
        count: int | None = None,
    ) -> JSONValue:
        """GET /documents/{document_id}/commands."""
        options = _provided(
            start=start,
            end=end,
            count=count,
        )
        return self._api.list_share_document_commands(
            document_id=document_id,
            **options,
        )

    def connect_course(self, course_id: Identifier) -> AbstractContextManager[Any]:
        return self._api.connect_share("course", course_id=course_id)

    def connect_note(self, note_id: Identifier) -> AbstractContextManager[Any]:
        return self._api.connect_share("note", note_id=note_id)
