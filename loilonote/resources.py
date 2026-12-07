"""High-level resources backed by the existing synchronous client."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from .documents import EditorIdentity, NoteDocument
from .errors import ProtocolError
from .models import Identifier, MaterialFolder

if TYPE_CHECKING:
    from .client import LoiLoNote


def _id(value: Any) -> Identifier:
    if type(value) not in (int, str) or value == "":
        raise ProtocolError("Resource response is missing a valid ID")
    return value


def _name(raw: Mapping[str, Any]) -> str | None:
    value = raw.get("name")
    return value if isinstance(value, str) else None


def _object(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ProtocolError("Expected a JSON resource object")
    return value


def _pages(
    fetch: Callable[..., Any],
    key: str,
    *,
    page_size: int,
    max_items: int | None,
) -> Iterator[dict[str, Any]]:
    if type(page_size) is not int or page_size < 1:
        raise ValueError("page_size must be a positive integer")
    if max_items is not None and (type(max_items) is not int or max_items < 0):
        raise ValueError("max_items must be a non-negative integer")
    if max_items == 0:
        return
    cursor = None
    seen: set[str] = set()
    count = 0
    while True:
        page = _object(fetch(limit=page_size, next_page_key=cursor))
        items = page.get(key)
        if not isinstance(items, list):
            raise ProtocolError("Expected a paginated resource list")
        for item in items:
            yield _object(item)
            count += 1
            if max_items is not None and count >= max_items:
                return
        cursor = page.get("next_page_key")
        if cursor is None or cursor == "":
            return
        if not isinstance(cursor, str) or cursor in seen:
            raise ProtocolError("Invalid or repeated pagination cursor")
        seen.add(cursor)


@dataclass(frozen=True, slots=True)
class CourseRef:
    id: Identifier
    name: str | None
    raw: Mapping[str, Any] = field(repr=False)
    _client: LoiLoNote = field(repr=False, compare=False)

    @property
    def notes(self) -> Notes:
        return Notes(self._client, course_id=self.id)


@dataclass(frozen=True, slots=True)
class NoteRef:
    id: Identifier
    name: str | None
    course_id: Identifier
    raw: Mapping[str, Any] = field(repr=False)
    _client: LoiLoNote = field(repr=False, compare=False)

    def open(self, *, editor: EditorIdentity | None = None) -> NoteDocument:
        if self.raw.get("is_shared") is True:
            raise ProtocolError("Shared notes are not supported by the private editor")
        return Notes(self._client, course_id=self.course_id).get(self.id, editor=editor)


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


class Notes:
    def __init__(
        self, client: LoiLoNote, *, course_id: Identifier | None = None
    ) -> None:
        self._client = client
        self._course_id = course_id

    def _scope(self, course_id: Identifier | None) -> Identifier | None:
        if self._course_id is not None and course_id is not None:
            if str(self._course_id) != str(course_id):
                raise ValueError("course_id does not match this course resource")
        return self._course_id if self._course_id is not None else course_id

    def iter(
        self,
        course_id: Identifier | None = None,
        *,
        page_size: int = 50,
        max_items: int | None = None,
        order_by: str = "update_time_asc",
    ) -> Iterator[NoteRef]:
        scope = self._scope(course_id)
        if scope is None:
            scope = "self-study"

        def fetch(**kwargs: Any) -> Any:
            return self._client.list_notes(course_id=scope, order_by=order_by, **kwargs)

        for raw in _pages(fetch, "notes", page_size=page_size, max_items=max_items):
            yield NoteRef(_id(raw.get("id")), _name(raw), scope, raw, self._client)

    def list(
        self,
        course_id: Identifier | None = None,
        *,
        page_size: int = 50,
        max_items: int | None = None,
        order_by: str = "update_time_asc",
    ) -> list[NoteRef]:
        return list(
            self.iter(
                course_id,
                page_size=page_size,
                max_items=max_items,
                order_by=order_by,
            )
        )

    def get(
        self,
        note_id: Identifier,
        *,
        course_id: Identifier | None = None,
        editor: EditorIdentity | None = None,
    ) -> NoteDocument:
        scope = self._scope(course_id)
        return NoteDocument(
            self._client,
            note_id,
            self._client.download_note(note_id),
            course_id=scope,
            editor=editor,
        )

    def download(self, note_id: Identifier) -> bytes:
        return self._client.download_note(note_id)

    def search(self, text_query: str) -> list[dict[str, Any]]:
        """Search all accessible notes, not just the bound course."""
        return self._client.search_notes(text_query)


class Materials:
    def __init__(self, client: LoiLoNote) -> None:
        self._client = client

    def get(self, group_id: Identifier) -> MaterialFolder:
        return self._client.get_material_folder(group_id)

    def download(self, document_id: Identifier) -> bytes:
        return self._client.download_document(document_id)

    def download_asset(self, asset_id: Identifier) -> bytes:
        return self._client.download_asset(asset_id)

    def search(self, text_query: str) -> dict[str, Any]:
        return self._client.search_materials(text_query)


class Assignments:
    def __init__(self, client: LoiLoNote) -> None:
        self._client = client

    def iter(
        self,
        course_id: Identifier,
        *,
        page_size: int = 50,
        max_items: int | None = None,
    ) -> Iterator[dict[str, Any]]:
        def fetch(**kwargs: Any) -> Any:
            return self._client.list_submissions(course_id, **kwargs)

        yield from _pages(
            fetch, "submissions", page_size=page_size, max_items=max_items
        )

    def list(
        self,
        course_id: Identifier,
        *,
        page_size: int = 50,
        max_items: int | None = None,
    ) -> list[dict[str, Any]]:
        return list(self.iter(course_id, page_size=page_size, max_items=max_items))
