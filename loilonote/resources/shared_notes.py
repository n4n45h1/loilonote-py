"""SharedNotes resource operations."""

from __future__ import annotations

from .._internal.client import APIClient
from ..models import Identifier, JSONValue, Upload
from ._common import _provided


class SharedNotes:
    def __init__(self, api: APIClient) -> None:
        self._api = api

    def list(
        self,
        *,
        course_id: Identifier,
        next_page_key: str | None = None,
        limit: int | None = None,
        order_by: str | None = None,
    ) -> JSONValue:
        """GET /notes/shared/v3."""
        options = _provided(
            next_page_key=next_page_key,
            limit=limit,
            order_by=order_by,
        )
        return self._api.list_shared_notes(course_id=course_id, **options)

    def list_trashed(
        self,
        *,
        course_id: Identifier,
        next_page_key: str | None = None,
    ) -> JSONValue:
        """GET /notes/trash/shared/v2."""
        options = _provided(
            next_page_key=next_page_key,
        )
        return self._api.list_trashed_shared_notes(course_id=course_id, **options)

    def config(self) -> JSONValue:
        """GET /lns_share_work."""
        return self._api.get_share_work_config()

    def thumbnail(self, note_id: Identifier, level: JSONValue) -> bytes:
        """GET /notes/{note_id}/snapshot/thumbnails/{level}."""
        return self._api.get_shared_note_thumbnail(note_id=note_id, level=level)

    def restore(self, *, note_ids: list[Identifier]) -> JSONValue:
        """POST /notes/restore/shared."""
        return self._api.restore_shared_notes(note_ids=note_ids)

    def share(
        self,
        note_id: Identifier,
        *,
        protocol_version: str,
        teacher_permission: JSONValue,
        student_permission: JSONValue,
        note_group_id: Identifier | None = None,
        members: JSONValue | None = None,
    ) -> JSONValue:
        """POST /notes/{note_id}/make_shared."""
        options = _provided(
            note_group_id=note_group_id,
            members=members,
        )
        return self._api.make_note_shared(
            note_id=note_id,
            protocol_version=protocol_version,
            teacher_permission=teacher_permission,
            student_permission=student_permission,
            **options,
        )

    def create_per_student(
        self,
        *,
        protocol_version: str,
        course_id: Identifier,
        note_group_name: str,
        teacher_permission: JSONValue,
        student_permission: JSONValue,
        data: Upload | bytes,
        thumbnails: JSONValue | None = None,
    ) -> JSONValue:
        """POST /notes/shared/per_student."""
        options = _provided(
            thumbnails=thumbnails,
        )
        return self._api.create_shared_notes_per_student(
            protocol_version=protocol_version,
            course_id=course_id,
            note_group_name=note_group_name,
            teacher_permission=teacher_permission,
            student_permission=student_permission,
            data=data,
            **options,
        )

    def upload_thumbnails(
        self,
        note_id: Identifier,
        *,
        revision: JSONValue,
        thumbnails: JSONValue,
    ) -> JSONValue:
        """POST /notes/{note_id}/snapshot/thumbnails."""
        return self._api.upload_shared_note_thumbnails(
            note_id=note_id,
            revision=revision,
            thumbnails=thumbnails,
        )

    def set_unlocked(
        self,
        course_id: Identifier,
        *,
        unlocked: bool,
        duration: JSONValue | None = None,
        shared_note_unlock_finish_at: JSONValue | None = None,
    ) -> JSONValue:
        """POST /courses/{course_id}/shared_note_unlocked."""
        options = _provided(
            duration=duration,
            shared_note_unlock_finish_at=shared_note_unlock_finish_at,
        )
        return self._api.set_shared_note_unlocked(
            course_id=course_id,
            unlocked=unlocked,
            **options,
        )
