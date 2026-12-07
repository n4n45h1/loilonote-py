"""Attendance resource operations."""

from __future__ import annotations

from .._internal.client import APIClient
from ..models import Identifier, JSONValue


class Attendance:
    def __init__(self, api: APIClient) -> None:
        self._api = api

    def get_cover(self, attendance_id: Identifier) -> JSONValue:
        """GET /attendance/{attendance_id}/cover."""
        return self._api.get_attendance_cover(attendance_id=attendance_id)

    def create(self) -> JSONValue:
        """POST /attendance/new."""
        return self._api.create_attendance()

    def fork(self, attendance_id: Identifier) -> JSONValue:
        """POST /attendance/{attendance_id}/fork."""
        return self._api.fork_attendance(attendance_id=attendance_id)
