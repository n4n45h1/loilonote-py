"""Submission box resources."""

from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING, Any

from ..models import Identifier
from ._common import Record, _pages

if TYPE_CHECKING:
    from ..client import LoiLoNote


class AssignmentRef(Record):
    __slots__ = ()

    @property
    def submission_number(self) -> Identifier | None:
        value = self.raw.get("submission_number")
        return value if type(value) in (int, str) else None


class Assignments:
    def __init__(
        self, client: LoiLoNote, *, course_id: Identifier | None = None
    ) -> None:
        self._client = client
        self._course_id = course_id

    def iter(
        self,
        course_id: Identifier | None = None,
        *,
        page_size: int = 50,
        max_items: int | None = None,
    ) -> Iterator[AssignmentRef]:
        if self._course_id is not None:
            if course_id is not None and str(course_id) != str(self._course_id):
                raise ValueError("course_id does not match this course resource")
            course_id = self._course_id
        if course_id is None:
            raise ValueError("Specify a course_id")

        def fetch(**kwargs: Any) -> Any:
            return self._client.list_submissions(course_id, **kwargs)

        for raw in _pages(
            fetch, "submissions", page_size=page_size, max_items=max_items
        ):
            yield AssignmentRef(raw)

    def list(
        self,
        course_id: Identifier | None = None,
        *,
        page_size: int = 50,
        max_items: int | None = None,
    ) -> list[AssignmentRef]:
        return list(self.iter(course_id, page_size=page_size, max_items=max_items))
