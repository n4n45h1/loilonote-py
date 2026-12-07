"""Typed, explicitly saved edits for ordinary private note archives."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, overload

from PIL.Image import Image

from .card_operations import (
    connect_cards,
    delete_card,
    disconnect_cards,
    duplicate_card,
    nest_card,
)
from .errors import NoteConflictError, ProtocolError
from .models import Identifier, Upload
from .note_archive import _pack_note, _read_note, add_text_card, edit_card
from .render import render_card, render_note, render_note_pdf

if TYPE_CHECKING:
    from .client import LoiLoNote


@dataclass(frozen=True, slots=True)
class EditorIdentity:
    """The authenticated user's own ID, display name and device ID."""

    user_id: int
    display_name: str
    device_id: str = field(repr=False)

    def __post_init__(self) -> None:
        if type(self.user_id) is not int or self.user_id <= 0:
            raise ValueError("Editor user_id must be a positive integer")
        if not isinstance(self.display_name, str) or not self.display_name.strip():
            raise ValueError("Editor display_name must not be blank")
        if not isinstance(self.device_id, str) or not self.device_id.strip():
            raise ValueError("Editor device_id must not be blank")


@dataclass(frozen=True, slots=True)
class Card:
    """A snapshot of a card; text is present only for known title gadgets."""

    id: str
    kind: str
    text: str | None = field(repr=False)


class Cards(Sequence[Card]):
    """Live view of a note's cards. Mutations are local until note.save()."""

    def __init__(self, document: NoteDocument) -> None:
        self._document = document

    def list(self) -> list[Card]:
        return list(self._document._card_snapshots())

    def get(self, card_id: str) -> Card:
        for card in self:
            if card.id == card_id:
                return card
        raise KeyError(card_id)

    def __len__(self) -> int:
        return len(self._document._card_snapshots())

    def __iter__(self) -> Iterator[Card]:
        return iter(self._document._card_snapshots())

    @overload
    def __getitem__(self, index: int) -> Card: ...

    @overload
    def __getitem__(self, index: slice) -> tuple[Card, ...]: ...

    def __getitem__(self, index: int | slice) -> Card | tuple[Card, ...]:
        return self._document._card_snapshots()[index]

    def __eq__(self, other: object) -> bool:
        if isinstance(other, (Cards, tuple, list)):
            return tuple(self) == tuple(other)
        return NotImplemented

    def add_text(
        self,
        text: str,
        *,
        position: tuple[float, float] | None = None,
        font_size: float = 30,
        text_color: str = "#FF000000",
    ) -> Card:
        return self._document.add_text(
            text, position=position, font_size=font_size, text_color=text_color
        )

    def edit(
        self,
        card_id: str,
        *,
        background_color: str | None = None,
        position: tuple[float, float] | None = None,
    ) -> Card:
        self._document.edit_card(
            card_id, background_color=background_color, position=position
        )
        return self.get(card_id)

    def connect(self, from_id: str, to_id: str) -> None:
        self._document.connect(from_id, to_id)

    def disconnect(self, from_id: str, to_id: str) -> None:
        self._document.disconnect(from_id, to_id)

    def nest(
        self,
        card_id: str,
        parent_id: str | None,
        *,
        position: tuple[float, float] | None = None,
        scale: float = 1,
    ) -> None:
        self._document.nest(card_id, parent_id, position=position, scale=scale)

    def duplicate(self, card_id: str, *, position: tuple[float, float]) -> Card:
        return self._document.duplicate(card_id, position=position)

    def delete(self, card_id: str) -> None:
        self._document.delete(card_id)

    def render(
        self,
        card_id: str,
        *,
        fetch_assets: bool = False,
        font_path: str | Path | None = None,
        max_size: int = 1024,
    ) -> Image:
        return render_card(
            self._document.archive,
            card_id,
            self._document._client if fetch_assets else None,
            font_path=font_path,
            max_size=max_size,
        )


class NoteDocument:
    """Local editable snapshot of a supported private note.

    Edits are local until save() is explicitly called. The revision check
    before saving is best effort, not an atomic compare-and-swap.
    """

    def __init__(
        self,
        client: LoiLoNote,
        note_id: Identifier,
        archive: bytes,
        *,
        course_id: Identifier | None = None,
        editor: EditorIdentity | None = None,
        metadata: Mapping[str, Any] | None = None,
    ) -> None:
        _, _, _, self._base_version, _ = _read_note(archive)
        self._client = client
        self.id = note_id
        self.course_id = course_id
        self._editor = editor
        self._metadata = dict(metadata) if metadata is not None else None
        self._saved = archive
        self._archive = archive
        self._pending: tuple[Upload, int, list[str]] | None = None

    @property
    def archive(self) -> bytes:
        """The current local archive, including unsaved edits."""
        return self._archive

    @property
    def version(self) -> int:
        """Last downloaded or successfully saved server revision."""
        return self._base_version

    @property
    def dirty(self) -> bool:
        return self._pending is not None

    @property
    def raw(self) -> Mapping[str, Any]:
        """Note metadata, fetched lazily if not supplied by the listing."""
        if self._metadata is None:
            raw = self._client.get_note_info(self.id)
            if not isinstance(raw, dict):
                raise ProtocolError("Expected note metadata")
            self._metadata = raw
        return self._metadata

    @property
    def name(self) -> str | None:
        value = self.raw.get("name")
        return value if isinstance(value, str) else None

    @property
    def cards(self) -> Cards:
        return Cards(self)

    def _card_snapshots(self) -> tuple[Card, ...]:
        _, body, _, _, _ = _read_note(self._archive)
        result = []
        for frame in body["data"]["frames"]:
            title = frame["gadgets"].get("title") or {}
            text = title.get("text")
            result.append(
                Card(
                    frame["id"],
                    frame["type"],
                    text if isinstance(text, str) else None,
                )
            )
        return tuple(result)

    @property
    def text(self) -> str:
        """Join known card text; does not perform OCR or audio transcription."""
        return "\n\n".join(card.text for card in self.cards if card.text)

    def _identity(self) -> EditorIdentity:
        if self._editor is None:
            raise ValueError("An explicit EditorIdentity is required for edits")
        return self._editor

    def _apply(self, revision: tuple[Upload, int, list[str]]) -> None:
        data, version, assets = revision
        if version != self._base_version + 1:
            # Multiple local edits must still become a single server revision.
            entries, body, header, _, _ = _read_note(data.content)
            editor = self._identity()
            data, version, assets = _pack_note(
                entries,
                body,
                header,
                self._base_version,
                assets,
                editor.user_id,
                editor.device_id,
            )
        self._archive = data.content
        self._pending = data, version, assets

    def add_text(
        self,
        text: str,
        *,
        position: tuple[float, float] | None = None,
        font_size: float = 30,
        text_color: str = "#FF000000",
    ) -> Card:
        editor = self._identity()
        before = {card.id for card in self.cards}
        self._apply(
            add_text_card(
                self._archive,
                text,
                author_id=editor.user_id,
                author_name=editor.display_name,
                device_id=editor.device_id,
                position=position,
                font_size=font_size,
                text_color=text_color,
            )
        )
        return next(card for card in self.cards if card.id not in before)

    def edit_card(
        self,
        card_id: str,
        *,
        background_color: str | None = None,
        position: tuple[float, float] | None = None,
    ) -> None:
        editor = self._identity()
        self._apply(
            edit_card(
                self._archive,
                card_id,
                updater_id=editor.user_id,
                device_id=editor.device_id,
                background_color=background_color,
                position=position,
            )
        )

    def connect(self, from_id: str, to_id: str) -> None:
        editor = self._identity()
        self._apply(
            connect_cards(
                self._archive,
                from_id,
                to_id,
                updater_id=editor.user_id,
                device_id=editor.device_id,
            )
        )

    def disconnect(self, from_id: str, to_id: str) -> None:
        editor = self._identity()
        self._apply(
            disconnect_cards(
                self._archive,
                from_id,
                to_id,
                updater_id=editor.user_id,
                device_id=editor.device_id,
            )
        )

    def nest(
        self,
        card_id: str,
        parent_id: str | None,
        *,
        position: tuple[float, float] | None = None,
        scale: float = 1,
    ) -> None:
        editor = self._identity()
        self._apply(
            nest_card(
                self._archive,
                card_id,
                parent_id,
                updater_id=editor.user_id,
                device_id=editor.device_id,
                position=position,
                scale=scale,
            )
        )

    def duplicate(self, card_id: str, *, position: tuple[float, float]) -> Card:
        editor = self._identity()
        before = {card.id for card in self.cards}
        revision = duplicate_card(
            self._archive,
            card_id,
            updater_id=editor.user_id,
            device_id=editor.device_id,
            position=position,
        )
        _, body, _, _, _ = _read_note(revision[0].content)

        def new_roots(nodes: list[dict[str, Any]]) -> Iterator[str]:
            for node in nodes:
                if node["id"] not in before:
                    yield node["id"]
                else:
                    yield from new_roots(node.get("children", []))

        roots = list(new_roots(body["data"]["tree_states"]))
        if len(roots) != 1:
            raise ProtocolError("Could not identify the duplicated card")
        self._apply(revision)
        return self.cards.get(roots[0])

    def delete(self, card_id: str) -> None:
        """Remove a card and its descendants locally."""
        editor = self._identity()
        self._apply(
            delete_card(
                self._archive,
                card_id,
                updater_id=editor.user_id,
                device_id=editor.device_id,
            )
        )

    def discard(self) -> None:
        """Discard local changes without a network request."""
        self._archive = self._saved
        self._pending = None

    def save(self) -> Any:
        """Explicitly upload changes to the selected private note.

        A missing or changed remote revision prevents the upload. Another
        editor could still race between the HEAD check and the upload.
        There is no automatic retry or merge.
        """
        if self._pending is None:
            return None
        if self.course_id is None:
            raise ValueError("Specify the note's course_id or 'self-study' to save")
        self._identity()
        remote = self._client.get_note_headers(self.id).version
        if remote is None:
            raise ProtocolError("Cannot verify the current note revision")
        if remote != self._base_version:
            raise NoteConflictError("Note revision changed; reload before editing")
        data, version, assets = self._pending
        result = self._client.upload_note(
            id=self.id,
            course_id=self.course_id,
            version=version,
            data=data,
            assets=assets,
        )
        self._base_version = version
        self._saved = self._archive
        self._pending = None
        return result

    def render(
        self,
        *,
        fetch_assets: bool = False,
        font_path: str | Path | None = None,
        max_size: int = 1600,
    ) -> Image:
        return render_note(
            self._archive,
            self._client if fetch_assets else None,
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
        return render_note_pdf(
            self._archive,
            self._client if fetch_assets else None,
            card_ids=card_ids,
            font_path=font_path,
            max_size=max_size,
        )
