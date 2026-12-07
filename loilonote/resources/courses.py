"""Course resources."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from ..errors import ProtocolError
from ..models import Identifier
from ._common import _id, _name, _object
from .assignments import Assignments
from .notes import Notes

if TYPE_CHECKING:
    from ..client import LoiLoNote


@dataclass(frozen=True, slots=True)
class CourseRef:
    id: Identifier
    name: str | None
    raw: Mapping[str, Any] = field(repr=False)
    _client: LoiLoNote = field(repr=False, compare=False)

    @property
    def notes(self) -> Notes:
        return Notes(self._client, course_id=self.id)

    @property
    def assignments(self) -> Assignments:
        return Assignments(self._client, course_id=self.id)


class Courses:
    def __init__(self, client: LoiLoNote) -> None:
        self._client = client

    def list(self) -> list[CourseRef]:
        groups = self._client.list_courses()
        if not isinstance(groups, list):
            raise ProtocolError("Expected a course group list")
        result = []
        for group in groups:
            courses = _object(group).get("courses", [])
            if not isinstance(courses, list):
                raise ProtocolError("Expected a course list")
            for item in courses:
                raw = _object(item)
                result.append(
                    CourseRef(_id(raw.get("course_id")), _name(raw), raw, self._client)
                )
        return result

    def get(self, course_id: Identifier) -> CourseRef:
        raw = _object(self._client.get_course(course_id))
        return CourseRef(course_id, _name(raw), raw, self._client)
