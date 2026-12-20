"""Notes, their metadata and local editing state."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path
from typing import Any

from PIL.Image import Image

from .._formats.cards import export_note_archive
from .._formats.note import _pack_note, _read_note
from .._internal.client import APIClient
from ..exceptions import NoteConflictError, ProtocolError
from ..models import Download, Editor, Identifier, JSONValue, NoteHeaders, Upload
from ..rendering import _renderer
from ._common import Record, _id, _name, _object, _pages, _provided
from .cards import Cards


class NoteSearchHit(Record):
    __slots__ = ()


class Note:
    """A single note with lazily loaded content and explicit local editing."""

    def __init__(
        self,
        api: APIClient,
        note_id: Identifier,
        *,
        course_id: Identifier | None = None,
        editor: Editor | None = None,
        metadata: Mapping[str, Any] | None = None,
        archive: bytes | None = None,
    ) -> None:
        self._api = api
        self._id = note_id
        self._course_id = course_id
        self._editor = editor
        self._metadata = dict(metadata) if metadata is not None else None
        self._saved: bytes | None = None
        self._archive: bytes | None = None
        self._base_version: int | None = None
        self._pending: tuple[Upload, int, list[str]] | None = None
        self._cards = Cards(self)
        if archive is not None:
            self._load(archive)

    @property
    def id(self) -> Identifier:
        return self._id

    @property
    def course_id(self) -> Identifier | None:
        return self._course_id

    @property
    def raw(self) -> Mapping[str, Any]:
        if self._metadata is None:
            self._metadata = _object(self._api.get_note_info(self.id))
        return self._metadata

    @property
    def name(self) -> str | None:
        return _name(self.raw)

    def _load(self, archive: bytes) -> None:
        _, _, _, version, _ = _read_note(archive)
        self._base_version = version
        self._saved = self._archive = archive

    @property
    def archive(self) -> bytes:
        if self._archive is None:
            if self._metadata is not None and self._metadata.get("is_shared") is True:
                raise ProtocolError("Shared notes are not supported by the note editor")
            self._load(self._api.download_note(self.id))
        assert self._archive is not None
        return self._archive

    @property
    def version(self) -> int:
        self.archive
        assert self._base_version is not None
        return self._base_version

    @property
    def dirty(self) -> bool:
        return self._pending is not None

    @property
    def cards(self) -> Cards:
        return self._cards

    @property
    def text(self) -> str:
        """Join known card text; no OCR or transcription is performed."""
        return "\n\n".join(card.text for card in self.cards if card.text)

    def _identity(self) -> Editor:
        if self._editor is not None:
            return self._editor
        derived = self._api.derive_editor()
        if derived is None:
            raise ValueError("Configure an Editor for the client before editing")
        return derived

    def _apply(self, revision: tuple[Upload, int, list[str]]) -> None:
        data, version, assets = revision
        base = self.version
        if version != base + 1:
            entries, body, header, _, _ = _read_note(data.content)
            editor = self._identity()
            data, version, assets = _pack_note(
                entries, body, header, base, assets, editor.user_id, editor.device_id
            )
        self._archive = data.content
        self._pending = data, version, assets

    def discard(self) -> None:
        """Discard local note edits; uploaded media assets may remain."""
        self._archive = self._saved
        self._pending = None

    def save(self) -> JSONValue:
        """Save a local revision after a non-atomic remote revision check."""
        if self._pending is None:
            return None
        if self.course_id is None:
            raise ValueError("Specify the note's course_id or 'self-study' to save")
        self._identity()
        remote = self._api.get_note_headers(self.id).version
        if remote is None:
            raise ProtocolError("Cannot verify the current note revision")
        if remote != self.version:
            raise NoteConflictError("Note revision changed; reload before editing")
        data, version, assets = self._pending
        result = self._api.upload_note(
            id=self.id,
            course_id=self.course_id,
            version=version,
            data=data,
            assets=assets,
        )
        self._base_version = version
        self._saved = self._archive
        self._pending = None
        self._metadata = None
        return result

    def render(
        self,
        *,
        fetch_assets: bool = False,
        font_path: str | Path | None = None,
        max_size: int = 1600,
    ) -> Image:
        return _renderer.render_note(
            self.archive,
            self._api if fetch_assets else None,
            font_path=font_path,
            max_size=max_size,
        )

    def pdf(
        self,
        *,
        card_ids: Iterable[str] | None = None,
        fetch_assets: bool = False,
        font_path: str | Path | None = None,
        max_size: int = 1024,
    ) -> bytes:
        return _renderer.render_note_pdf(
            self.archive,
            self._api if fetch_assets else None,
            card_ids=card_ids,
            font_path=font_path,
            max_size=max_size,
        )

    def export(self) -> bytes:
        """Export the saved server note with its referenced assets."""
        if self.dirty:
            raise ValueError("Save or discard local changes before exporting")
        return export_note_archive(self._api, self.id)


class Notes:
    def __init__(
        self,
        api: APIClient,
        *,
        course_id: Identifier | None = None,
        editor: Editor | None = None,
    ) -> None:
        self._api = api
        self._course_id = course_id
        self._editor = editor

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
    ) -> Iterator[Note]:
        scope = self._scope(course_id)
        if scope is None:
            scope = "self-study"

        def fetch(**kwargs: Any) -> Any:
            return self._api.list_notes(course_id=scope, order_by=order_by, **kwargs)

        for raw in _pages(fetch, "notes", page_size=page_size, max_items=max_items):
            yield Note(
                self._api,
                _id(raw.get("id")),
                course_id=scope,
                editor=self._editor,
                metadata=raw,
            )

    def list(
        self,
        course_id: Identifier | None = None,
        *,
        page_size: int = 50,
        max_items: int | None = None,
        order_by: str = "update_time_asc",
    ) -> list[Note]:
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
        archive: bytes | None = None,
    ) -> Note:
        scope = self._scope(course_id)
        if archive is None:
            archive = self._api.download_note(note_id)
        return Note(
            self._api,
            note_id,
            course_id=scope,
            editor=self._editor,
            archive=archive,
        )

    def download(self, note_id: Identifier) -> bytes:
        return self._api.download_note(note_id)

    def search(self, query: str, *, timeout: float = 15.0) -> list[NoteSearchHit]:
        if self._course_id is not None:
            raise ValueError("Use client.notes.search() for global note search")
        return [
            NoteSearchHit(_object(hit))
            for hit in self._api.search_notes(query, timeout=timeout)
        ]

    def course_metadata(
        self,
        note_id: Identifier,
        *,
        course_id: Identifier | None = None,
    ) -> JSONValue:
        """GET /courses/{course_id}/notes/{note_id}."""
        course_id = self._scope(course_id)
        if course_id is None:
            course_id = "self-study"
        options = _provided(
            course_id=course_id,
        )
        return self._api.get_course_note(note_id=note_id, **options)

    def metadata(self, note_id: Identifier) -> JSONValue:
        """GET /notes/{note_id}/info."""
        return self._api.get_note_info(note_id=note_id)

    def headers(self, note_id: Identifier) -> NoteHeaders:
        """HEAD /notes/{note_id}."""
        return self._api.get_note_headers(note_id=note_id)

    def list_trashed(
        self,
        *,
        course_id: Identifier | None = None,
        next_page_key: str | None = None,
    ) -> JSONValue:
        """GET /notes/trash."""
        course_id = self._scope(course_id)
        if course_id is None:
            course_id = "self-study"
        options = _provided(
            course_id=course_id,
            next_page_key=next_page_key,
        )
        return self._api.list_trashed_notes(**options)

    def list_members(self, note_id: Identifier) -> JSONValue:
        """GET /notes/{note_id}/members."""
        return self._api.list_note_members(note_id=note_id)

    def download_snapshot(
        self,
        note_id: Identifier,
        *,
        protocol_version: str,
    ) -> Download:
        """GET /notes/{note_id}/snapshot."""
        return self._api.download_note_snapshot(
            note_id=note_id,
            protocol_version=protocol_version,
        )

    def download_snapshot_by_id(
        self,
        note_id: Identifier,
        snapshot_id: Identifier,
    ) -> bytes:
        """GET /notes/{note_id}/snapshots/{snapshot_id}."""
        return self._api.download_note_snapshot_by_id(
            note_id=note_id,
            snapshot_id=snapshot_id,
        )

    def list_snapshots(
        self,
        note_id: Identifier,
        *,
        next_page_key: str | None = None,
        limit: int | None = None,
        sampling_period: int | None = None,
        order_by: str | None = None,
        before_updated_at: JSONValue | None = None,
        since_updated_at: JSONValue | None = None,
    ) -> JSONValue:
        """GET /notes/{note_id}/snapshot_history."""
        options = _provided(
            next_page_key=next_page_key,
            limit=limit,
            sampling_period=sampling_period,
            order_by=order_by,
            before_updated_at=before_updated_at,
            since_updated_at=since_updated_at,
        )
        return self._api.list_note_snapshot_history(note_id=note_id, **options)

    def list_commands(
        self,
        note_id: Identifier,
        *,
        card_id: Identifier | None = None,
        limit: int | None = None,
        before: JSONValue | None = None,
        after: JSONValue | None = None,
        usernames: JSONValue | None = None,
        next_page_key: str | None = None,
        language: str | None = None,
        include_all: bool | None = None,
    ) -> JSONValue:
        """GET /notes/{note_id}/cmd_logs."""
        options = _provided(
            card_id=card_id,
            limit=limit,
            before=before,
            after=after,
            usernames=usernames,
            next_page_key=next_page_key,
            language=language,
            include_all=include_all,
        )
        return self._api.list_note_command_logs(note_id=note_id, **options)

    def download_commands(
        self,
        note_id: Identifier,
        *,
        card_id: Identifier | None = None,
        limit: int | None = None,
        before: JSONValue | None = None,
        after: JSONValue | None = None,
        usernames: JSONValue | None = None,
        next_page_key: str | None = None,
        language: str | None = None,
        include_all: bool | None = None,
        output_timezone: str | None = None,
    ) -> Download:
        """GET /notes/{note_id}/cmd_logs/download."""
        options = _provided(
            card_id=card_id,
            limit=limit,
            before=before,
            after=after,
            usernames=usernames,
            next_page_key=next_page_key,
            language=language,
            include_all=include_all,
            output_timezone=output_timezone,
        )
        return self._api.download_note_command_logs(note_id=note_id, **options)

    def thumbnail(self, note_id: Identifier, level: JSONValue) -> bytes:
        """GET /notes/{note_id}/thumbnails/{level}."""
        return self._api.get_note_thumbnail(note_id=note_id, level=level)

    def create(self, name: str, *, course_id: Identifier | None = None) -> Note:
        """Create a new empty note that the official client can open."""
        from .._formats.note import empty_archive

        editor = self._api.derive_editor()
        if editor is None:
            raise ValueError("Configure an Editor for the client before editing")
        scope = self._scope(course_id)
        upload_scope = scope
        result = self._api.create_note(
            name=name,
            version=1,
            data=empty_archive(user_id=editor.user_id, device_id=editor.device_id),
            **_provided(course_id=upload_scope),
        )
        note_id = _object(result).get("id")
        # saving requires an explicit scope; None means self-study here
        return self.get(note_id, course_id=scope or "self-study")

    def create_from_archive(
        self,
        *,
        name: str,
        version: int,
        data: Upload | bytes,
        course_id: Identifier | None = None,
    ) -> JSONValue:
        """POST /notes/upload."""
        course_id = self._scope(course_id)
        options = _provided(
            course_id=course_id,
        )
        return self._api.create_note(name=name, version=version, data=data, **options)

    def import_archive(
        self,
        *,
        file: Upload | bytes,
        course_id: Identifier | None = None,
    ) -> JSONValue:
        """POST /notes/import."""
        course_id = self._scope(course_id)
        options = _provided(
            course_id=course_id,
        )
        return self._api.import_note(file=file, **options)

    def copy(
        self,
        *,
        note_ids: list[Identifier],
        destination_course_id: Identifier,
        name_suffix: str | None = None,
    ) -> JSONValue:
        """POST /notes/multi_copy."""
        options = _provided(
            name_suffix=name_suffix,
        )
        return self._api.copy_notes(
            note_ids=note_ids,
            destination_course_id=destination_course_id,
            **options,
        )

    def restore(self, *, note_ids: list[Identifier]) -> JSONValue:
        """POST /notes/restore."""
        return self._api.restore_notes(note_ids=note_ids)

    def rename(self, note_id: Identifier, *, name: str) -> JSONValue:
        """POST /notes/{note_id}/rename."""
        return self._api.rename_note(note_id=note_id, name=name)

    def export_archive(self, note_id: Identifier, *, assets: JSONValue) -> bytes:
        """POST /notes/{note_id}/export."""
        return self._api.export_note(note_id=note_id, assets=assets)

    def update_permissions(
        self,
        note_id: Identifier,
        *,
        student_permission: JSONValue | None = None,
        teacher_permission: JSONValue | None = None,
    ) -> JSONValue:
        """PATCH /notes/{note_id}/info."""
        options = _provided(
            student_permission=student_permission,
            teacher_permission=teacher_permission,
        )
        return self._api.update_note_info(note_id=note_id, **options)

    def delete(self, note_id: Identifier) -> JSONValue:
        """DELETE /notes/{note_id}."""
        return self._api.delete_note(note_id=note_id)

    def add_members(self, note_id: Identifier, *, permissions: JSONValue) -> JSONValue:
        """POST /notes/{note_id}/members."""
        return self._api.add_note_permissions(note_id=note_id, permissions=permissions)

    def remove_members(
        self,
        note_id: Identifier,
        *,
        user_ids: list[Identifier],
    ) -> JSONValue:
        """POST /notes/{note_id}/members/delete/v2."""
        return self._api.remove_note_permissions(note_id=note_id, user_ids=user_ids)

    def update_members(
        self,
        note_id: Identifier,
        *,
        permissions: JSONValue,
    ) -> JSONValue:
        """PATCH /notes/{note_id}/members."""
        return self._api.update_note_permissions(
            note_id=note_id,
            permissions=permissions,
        )

    def leave(self, note_id: Identifier) -> JSONValue:
        """POST /notes/{note_id}/members/leave."""
        return self._api.leave_note(note_id=note_id)

    def create_snapshot(
        self,
        note_id: Identifier,
        *,
        protocol_version: str,
        revision: JSONValue,
        file: Upload | bytes,
    ) -> JSONValue:
        """POST /notes/{note_id}/snapshot."""
        return self._api.create_note_snapshot(
            note_id=note_id,
            protocol_version=protocol_version,
            revision=revision,
            file=file,
        )

    def delete_snapshots(
        self,
        note_id: Identifier,
        *,
        before_id: Identifier | None = None,
        after_id: Identifier | None = None,
    ) -> JSONValue:
        """POST /notes/{note_id}/snapshot_history/delete."""
        options = _provided(
            before_id=before_id,
            after_id=after_id,
        )
        return self._api.delete_note_snapshot_history(note_id=note_id, **options)

    def upload_thumbnails(
        self,
        note_id: Identifier,
        *,
        version: int,
        thumbnails: JSONValue,
    ) -> JSONValue:
        """POST /notes/{note_id}/thumbnails."""
        return self._api.upload_note_thumbnails(
            note_id=note_id,
            version=version,
            thumbnails=thumbnails,
        )

    def move_to_group(
        self,
        note_id: Identifier,
        *,
        note_group_id: Identifier,
    ) -> JSONValue:
        """PUT /notes/{note_id}/note_group."""
        return self._api.move_note_to_group(
            note_id=note_id,
            note_group_id=note_group_id,
        )

    def remove_from_group(self, note_id: Identifier) -> JSONValue:
        """DELETE /notes/{note_id}/note_group."""
        return self._api.move_note_out_of_group(note_id=note_id)
