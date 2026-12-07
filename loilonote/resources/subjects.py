"""Subjects resource operations."""

from __future__ import annotations

from .._internal.client import APIClient
from ..models import Identifier, JSONValue


class Subjects:
    def __init__(self, api: APIClient) -> None:
        self._api = api

    def join(self, subject_id: Identifier) -> JSONValue:
        """POST /subjects/{subject_id}/join."""
        return self._api.join_subject(subject_id=subject_id)

    def leave(self, subject_id: Identifier) -> JSONValue:
        """POST /subjects/{subject_id}/leave."""
        return self._api.leave_subject(subject_id=subject_id)
