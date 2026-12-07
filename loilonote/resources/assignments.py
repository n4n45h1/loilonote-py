"""Submission box resources."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from .._internal.client import APIClient
from ..models import Identifier, JSONValue, Upload
from ._common import Record, _pages, _provided


class Assignment(Record):
    __slots__ = ()

    @property
    def submission_number(self) -> Identifier | None:
        value = self.raw.get("submission_number")
        return value if type(value) in (int, str) else None


class Assignments:
    def __init__(
        self, api: APIClient, *, course_id: Identifier | None = None
    ) -> None:
        self._api = api
        self._course_id = course_id

    def _scope(self, course_id: Identifier | None) -> Identifier:
        if self._course_id is not None:
            if course_id is not None and str(course_id) != str(self._course_id):
                raise ValueError("course_id does not match this course resource")
            course_id = self._course_id
        if course_id is None:
            raise ValueError("Specify a course_id")
        return course_id

    def iter(
        self,
        course_id: Identifier | None = None,
        *,
        page_size: int = 50,
        max_items: int | None = None,
    ) -> Iterator[Assignment]:
        course_id = self._scope(course_id)

        def fetch(**kwargs: Any) -> Any:
            return self._api.list_submissions(course_id, **kwargs)

        for raw in _pages(
            fetch, "submissions", page_size=page_size, max_items=max_items
        ):
            yield Assignment(raw)

    def list(
        self,
        course_id: Identifier | None = None,
        *,
        page_size: int = 50,
        max_items: int | None = None,
    ) -> list[Assignment]:
        return list(self.iter(course_id, page_size=page_size, max_items=max_items))

    def get(
        self,
        submission_number: Identifier,
        *,
        course_id: Identifier | None = None,
    ) -> JSONValue:
        """GET /courses/{course_id}/submissions/{submission_number}/info."""
        course_id = self._scope(course_id)
        options = _provided(
            course_id=course_id,
        )
        return self._api.get_submission_info(
            submission_number=submission_number,
            **options,
        )

    def is_submitted(
        self,
        submission_number: Identifier,
        *,
        course_id: Identifier | None = None,
    ) -> JSONValue:
        """GET /courses/{course_id}/submissions/{submission_number}/submitted."""
        course_id = self._scope(course_id)
        options = _provided(
            course_id=course_id,
        )
        return self._api.is_submitted(submission_number=submission_number, **options)

    def list_answers(
        self,
        submission_number: Identifier,
        *,
        course_id: Identifier | None = None,
        next_page_key: str | None = None,
        limit: int | None = None,
    ) -> JSONValue:
        """GET /courses/{course_id}/submissions/{submission_number}/documents/v3."""
        course_id = self._scope(course_id)
        options = _provided(
            course_id=course_id,
            next_page_key=next_page_key,
            limit=limit,
        )
        return self._api.list_submission_answers(
            submission_number=submission_number,
            **options,
        )

    def list_active(self, *, course_ids: list[Identifier]) -> JSONValue:
        """GET /submission_messages/active."""
        return self._api.list_active_submission_messages(course_ids=course_ids)

    def list_history(
        self,
        submission_number: Identifier,
        author_id: Identifier,
        *,
        course_id: Identifier | None = None,
        limit: int | None = None,
        before_generation: int | None = None,
    ) -> JSONValue:
        """GET /courses/{course_id}/submissions/{submission_number}/authors/{author_id}/history."""
        course_id = self._scope(course_id)
        options = _provided(
            course_id=course_id,
            limit=limit,
            before_generation=before_generation,
        )
        return self._api.list_submission_history(
            submission_number=submission_number,
            author_id=author_id,
            **options,
        )

    def history_attributes(
        self,
        submission_number: Identifier,
        author_id: Identifier,
        *,
        course_id: Identifier | None = None,
    ) -> JSONValue:
        """GET /courses/{course_id}/submissions/{submission_number}/authors/{author_id}/history/attributes."""
        course_id = self._scope(course_id)
        options = _provided(
            course_id=course_id,
        )
        return self._api.get_submission_history_attributes(
            submission_number=submission_number,
            author_id=author_id,
            **options,
        )

    def submit(
        self,
        submission_number: Identifier,
        *,
        data: Upload | bytes,
        thumbnails: JSONValue,
        annotation_thumbnails: JSONValue,
        course_id: Identifier | None = None,
    ) -> JSONValue:
        """POST /courses/{course_id}/submissions/{submission_number}/v2."""
        course_id = self._scope(course_id)
        options = _provided(
            course_id=course_id,
        )
        return self._api.submit_document(
            submission_number=submission_number,
            data=data,
            thumbnails=thumbnails,
            annotation_thumbnails=annotation_thumbnails,
            **options,
        )

    def create(
        self,
        *,
        course_id: Identifier | None = None,
        submission_message: str | None = None,
        expiry: JSONValue | None = None,
        hide_author: bool | None = None,
        reveal_answer: bool | None = None,
        preparation: bool | None = None,
        real_time_feedback: bool | None = None,
        document_edit_method: JSONValue | None = None,
        open_at: JSONValue | None = None,
    ) -> JSONValue:
        """POST /courses/{course_id}/submissions."""
        course_id = self._scope(course_id)
        options = _provided(
            course_id=course_id,
            submission_message=submission_message,
            expiry=expiry,
            hide_author=hide_author,
            reveal_answer=reveal_answer,
            preparation=preparation,
            real_time_feedback=real_time_feedback,
            document_edit_method=document_edit_method,
            open_at=open_at,
        )
        return self._api.create_submission(**options)

    def update(
        self,
        submission_id: Identifier,
        *,
        course_id: Identifier | None = None,
        submission_message: str | None = None,
        expiry: JSONValue | None = None,
        hide_author: bool | None = None,
        reveal_answer: bool | None = None,
        preparation: bool | None = None,
        real_time_feedback: bool | None = None,
        document_edit_method: JSONValue | None = None,
        open_at: JSONValue | None = None,
    ) -> JSONValue:
        """PATCH /courses/{course_id}/submissions/{submission_id}."""
        course_id = self._scope(course_id)
        options = _provided(
            course_id=course_id,
            submission_message=submission_message,
            expiry=expiry,
            hide_author=hide_author,
            reveal_answer=reveal_answer,
            preparation=preparation,
            real_time_feedback=real_time_feedback,
            document_edit_method=document_edit_method,
            open_at=open_at,
        )
        return self._api.update_submission(submission_id=submission_id, **options)

    def delete(
        self,
        submission_id: Identifier,
        *,
        course_id: Identifier | None = None,
    ) -> JSONValue:
        """DELETE /courses/{course_id}/submissions/{submission_id}."""
        course_id = self._scope(course_id)
        options = _provided(
            course_id=course_id,
        )
        return self._api.delete_submission(submission_id=submission_id, **options)
