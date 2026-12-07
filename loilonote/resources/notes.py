"""Note listing, lookup and search."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from ..documents import EditorIdentity, NoteDocument
from ..errors import ProtocolError
from ..models import Identifier
from ._common import Record, _id, _name, _object, _pages

if TYPE_CHECKING:
    from ..client import LoiLoNote


class NoteSearchHit(Record):
    """A search hit; unrecognized server fields remain in raw."""

    __slots__ = ()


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
        return NoteDocument(
            self._client,
            self.id,
            self._client.download_note(self.id),
            course_id=self.course_id,
            editor=editor,
            metadata=self.raw,
        )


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

    def search(self, text_query: str) -> list[NoteSearchHit]:
        """Search accessible notes globally; course-scoped search is unavailable."""
        if self._course_id is not None:
            raise ValueError("Use client.notes.search() for global note search")
        return [
            NoteSearchHit(_object(hit)) for hit in self._client.search_notes(text_query)
        ]
