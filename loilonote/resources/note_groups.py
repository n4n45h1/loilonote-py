"""NoteGroups resource operations."""

from __future__ import annotations

from .._internal.client import APIClient
from ..models import Identifier, JSONValue
from ._common import _provided


class NoteGroups:
    def __init__(self, api: APIClient) -> None:
        self._api = api

    def get(self, group_id: Identifier) -> JSONValue:
        """GET /note_groups/{group_id}."""
        return self._api.get_note_group(group_id=group_id)

    def list_notes(
        self,
        group_id: Identifier,
        *,
        next_page_key: str | None = None,
        limit: int | None = None,
        order_by: str | None = None,
    ) -> JSONValue:
        """GET /note_groups/{group_id}/notes."""
        options = _provided(
            next_page_key=next_page_key,
            limit=limit,
            order_by=order_by,
        )
        return self._api.list_note_group_notes(group_id=group_id, **options)

    def create(
        self,
        *,
        note_group_name: str,
        course_id: Identifier,
        is_shared: bool,
    ) -> JSONValue:
        """POST /note_groups."""
        return self._api.create_note_group(
            note_group_name=note_group_name,
            course_id=course_id,
            is_shared=is_shared,
        )

    def rename(self, group_id: Identifier, *, name: str) -> JSONValue:
        """POST /note_groups/{group_id}/rename."""
        return self._api.rename_note_group(group_id=group_id, name=name)

    def restore(self, group_id: Identifier) -> JSONValue:
        """POST /note_groups/{group_id}/restore."""
        return self._api.restore_note_group(group_id=group_id)

    def update_permissions(
        self,
        group_id: Identifier,
        *,
        student_permission: JSONValue,
    ) -> JSONValue:
        """POST /note_groups/{group_id}/notes_permission."""
        return self._api.update_group_note_permissions(
            group_id=group_id,
            student_permission=student_permission,
        )

    def delete(self, group_id: Identifier) -> JSONValue:
        """DELETE /note_groups/{group_id}."""
        return self._api.delete_note_group(group_id=group_id)
