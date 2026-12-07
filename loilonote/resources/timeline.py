"""Timeline resource operations."""

from __future__ import annotations

from .._internal.client import APIClient
from ..models import Identifier, JSONValue, Upload
from ._common import _provided


class Timeline:
    def __init__(self, api: APIClient) -> None:
        self._api = api

    def list(
        self,
        course_id: Identifier,
        *,
        count: int | None = None,
        before: JSONValue | None = None,
        after: JSONValue | None = None,
        omit_submission_related: bool | None = None,
    ) -> JSONValue:
        """GET /courses/{course_id}/timeline_entries."""
        options = _provided(
            count=count,
            before=before,
            after=after,
            omit_submission_related=omit_submission_related,
        )
        return self._api.list_timeline(course_id=course_id, **options)

    def unread_count(self, course_id: Identifier) -> JSONValue:
        """GET /courses/{course_id}/timeline_entries/unread_count."""
        return self._api.get_timeline_unread_count(course_id=course_id)

    def list_reservations(
        self,
        *,
        course_id: Identifier | None = None,
        next_page_key: str | None = None,
        limit: int | None = None,
        order_by: str | None = None,
    ) -> JSONValue:
        """GET /share_reservations."""
        options = _provided(
            course_id=course_id,
            next_page_key=next_page_key,
            limit=limit,
            order_by=order_by,
        )
        return self._api.list_send_reservations(**options)

    def send(
        self,
        course_id: Identifier,
        *,
        data: Upload | bytes,
        send_to: JSONValue,
        thumbnails: JSONValue,
        annotation_thumbnails: JSONValue,
        send_at: JSONValue | None = None,
    ) -> JSONValue:
        """POST /courses/{course_id}/share/v2."""
        options = _provided(
            send_at=send_at,
        )
        return self._api.send_document(
            course_id=course_id,
            data=data,
            send_to=send_to,
            thumbnails=thumbnails,
            annotation_thumbnails=annotation_thumbnails,
            **options,
        )

    def reply_with_remark(
        self,
        document_id: Identifier,
        *,
        thumbnails: JSONValue | None = None,
        annotation_thumbnails: JSONValue | None = None,
        with_remark: bool | None = None,
    ) -> JSONValue:
        """POST /documents/{document_id}/reply/v2."""
        options = _provided(
            thumbnails=thumbnails,
            annotation_thumbnails=annotation_thumbnails,
            with_remark=with_remark,
        )
        return self._api.reply_to_document_v2(document_id=document_id, **options)

    def reply(
        self,
        document_id: Identifier,
        *,
        revision: JSONValue,
        data: Upload | bytes,
        thumbnails: JSONValue | None = None,
    ) -> JSONValue:
        """POST /documents/{document_id}/reply/v3."""
        options = _provided(
            thumbnails=thumbnails,
        )
        return self._api.reply_to_document(
            document_id=document_id,
            revision=revision,
            data=data,
            **options,
        )

    def update_reservation(
        self,
        reservation_id: Identifier,
        *,
        send_to: JSONValue,
        send_at: JSONValue,
    ) -> JSONValue:
        """PATCH /share_reservations/{reservation_id}."""
        return self._api.update_send_reservation(
            reservation_id=reservation_id,
            send_to=send_to,
            send_at=send_at,
        )

    def delete_reservation(self, reservation_id: Identifier) -> JSONValue:
        """DELETE /share_reservations/{reservation_id}."""
        return self._api.delete_send_reservation(reservation_id=reservation_id)

    def delete(self, course_id: Identifier, entry_id: Identifier) -> JSONValue:
        """DELETE /courses/{course_id}/timeline_entries/{entry_id}."""
        return self._api.delete_timeline_entry(course_id=course_id, entry_id=entry_id)
