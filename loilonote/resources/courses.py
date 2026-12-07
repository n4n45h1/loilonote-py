"""Courses and their scoped resources."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from .._internal.client import APIClient
from ..exceptions import ProtocolError
from ..models import Editor, Identifier, JSONValue
from ._common import _id, _name, _object, _provided
from .assignments import Assignments
from .notes import Notes


@dataclass(frozen=True, slots=True)
class Course:
    id: Identifier
    name: str | None
    raw: Mapping[str, Any] = field(repr=False)
    _api: APIClient = field(repr=False, compare=False)
    _editor: Editor | None = field(default=None, repr=False, compare=False)

    @property
    def notes(self) -> Notes:
        return Notes(self._api, course_id=self.id, editor=self._editor)

    @property
    def assignments(self) -> Assignments:
        return Assignments(self._api, course_id=self.id)


class Courses:
    def __init__(self, api: APIClient, *, editor: Editor | None = None) -> None:
        self._api = api
        self._editor = editor

    def list(self, *, include_all: bool | None = None) -> list[Course]:
        groups = self._api.list_courses(all=include_all)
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
                    Course(
                        _id(raw.get("course_id")),
                        _name(raw),
                        raw,
                        self._api,
                        self._editor,
                    )
                )
        return result

    def get(self, course_id: Identifier) -> Course:
        raw = _object(self._api.get_course(course_id))
        return Course(course_id, _name(raw), raw, self._api, self._editor)

    def list_closed_years(self) -> JSONValue:
        """GET /courses/ended."""
        return self._api.list_closed_years()

    def list_closed(self, year: int, *, include_all: bool | None = None) -> JSONValue:
        """GET /courses/ended/{year}/v2."""
        options = _provided(
            all=include_all,
        )
        return self._api.list_closed_courses(year=year, **options)

    def attributes(self, *, ids: list[Identifier]) -> JSONValue:
        """GET /courses/attributes."""
        return self._api.get_courses_attributes(ids=ids)

    def user_status(self, course_id: Identifier) -> JSONValue:
        """GET /courses/{course_id}/user_status."""
        return self._api.get_course_user_status(course_id=course_id)

    def teacher_status(self, course_id: Identifier) -> JSONValue:
        """GET /courses/{course_id}/teacher_status."""
        return self._api.get_course_teacher_status(course_id=course_id)

    def temporary_teachers(self, course_id: Identifier) -> JSONValue:
        """GET /courses/{course_id}/temporary_teachers."""
        return self._api.get_course_temporary_teachers(course_id=course_id)

    def for_subject(self, subject_id: Identifier) -> JSONValue:
        """GET /subjects/{subject_id}/courses/v2."""
        return self._api.list_subject_courses(subject_id=subject_id)

    def link(self, *, subject_id: Identifier, user_group_id: Identifier) -> JSONValue:
        """POST /courses."""
        return self._api.link_course(subject_id=subject_id, user_group_id=user_group_id)

    def create(self, *, subject_name: str, user_group_id: Identifier) -> JSONValue:
        """POST /courses."""
        return self._api.create_course(
            subject_name=subject_name,
            user_group_id=user_group_id,
        )

    def attend(self, course_id: Identifier) -> JSONValue:
        """POST /courses/{course_id}/attend."""
        return self._api.attend_course(course_id=course_id)

    def leave(self) -> JSONValue:
        """POST /courses/0/attend."""
        return self._api.leave_course()

    def delete(self, course_id: Identifier) -> JSONValue:
        """DELETE /courses/{course_id}."""
        return self._api.delete_course(course_id=course_id)
