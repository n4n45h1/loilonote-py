"""Card objects and note-local card editing."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, overload

from PIL.Image import Image

from .._formats.cards import (
    add_asset_card,
    connect_cards,
    delete_card,
    disconnect_cards,
    download_card_asset,
    duplicate_card,
    nest_card,
)
from .._formats.media import add_card_recording, add_photo_card, add_quiz_card
from .._formats.note import _read_note, add_text_card, edit_card, set_card_text
from .._formats.strokes import add_stroke
from ..exceptions import ProtocolError
from ..models import Upload
from ..rendering import _renderer

if TYPE_CHECKING:
    from .notes import Note


@dataclass(frozen=True, slots=True)
class Card:
    id: str
    kind: str
    text: str | None = field(repr=False)
    raw: Mapping[str, Any] = field(repr=False)


class Cards(Sequence[Card]):
    """Collection of cards in the note's current local snapshot."""

    def __init__(self, note: Note) -> None:
        self._note = note

    def _snapshots(self) -> tuple[Card, ...]:
        _, body, _, _, _ = _read_note(self._note.archive)
        result = []
        for frame in body["data"]["frames"]:
            title = frame["gadgets"].get("title") or {}
            text = title.get("text")
            result.append(
                Card(
                    frame["id"],
                    frame["type"],
                    text if isinstance(text, str) else None,
                    frame,
                )
            )
        return tuple(result)

    def list(self) -> list[Card]:
        return list(self._snapshots())

    def get(self, card_id: str) -> Card:
        for card in self:
            if card.id == card_id:
                return card
        raise KeyError(card_id)

    def __len__(self) -> int:
        return len(self._snapshots())

    def __iter__(self) -> Iterator[Card]:
        return iter(self._snapshots())

    @overload
    def __getitem__(self, index: int) -> Card: ...

    @overload
    def __getitem__(self, index: slice) -> tuple[Card, ...]: ...

    def __getitem__(self, index: int | slice) -> Card | tuple[Card, ...]:
        return self._snapshots()[index]

    def _new_card(self, revision: tuple[Upload, int, list[str]]) -> Card:
        before = {card.id for card in self}
        _, body, _, _, _ = _read_note(revision[0].content)

        def roots(nodes: list[dict[str, Any]]) -> Iterator[str]:
            for node in nodes:
                if node["id"] not in before:
                    yield node["id"]
                else:
                    yield from roots(node.get("children", []))

        new_ids = list(roots(body["data"]["tree_states"]))
        if len(new_ids) != 1:
            raise ProtocolError("Could not identify the new card")
        self._note._apply(revision)
        return self.get(new_ids[0])

    def add_text(
        self,
        text: str,
        *,
        position: tuple[float, float] | None = None,
        font_size: float = 30,
        text_color: str = "#FF000000",
        bold_spans: list[tuple[int, int]] | None = None,
    ) -> Card:
        editor = self._note._identity()
        return self._new_card(
            add_text_card(
                self._note.archive,
                text,
                author_id=editor.user_id,
                author_name=editor.display_name,
                device_id=editor.device_id,
                position=position,
                font_size=font_size,
                text_color=text_color,
                bold_spans=bold_spans,
            )
        )

    def add_markdown(
        self,
        md: str,
        *,
        x: float = 24,
        y: float = 24,
        spacing: float = 150,
        text_color: str = "#FF000000",
    ) -> list[Card]:
        """Add Markdown as a vertical stack of text cards.

        Headings become larger text, ``**bold**`` becomes real bold ranges.
        Returns the added cards in order.
        """
        from ..markdown import markdown_to_blocks

        added = []
        offset = y
        for block in markdown_to_blocks(md):
            added.append(
                self.add_text(
                    block.text,
                    position=(x, offset),
                    font_size=block.font_size,
                    text_color=text_color,
                    bold_spans=block.bold_spans or None,
                )
            )
            offset += spacing
        return added

    def edit(
        self,
        card_id: str,
        *,
        text: str | None = None,
        background_color: str | None = None,
        position: tuple[float, float] | None = None,
    ) -> Card:
        """Edit a card locally; text edits keep existing formatting ranges.

        Text replacement applies the minimal prefix/suffix diff with the web
        client's range semantics, so formatting outside the changed part is
        preserved and inserted text inherits the formatting at the edit point.
        """
        editor = self._note._identity()
        archive: bytes = self._note.archive
        if text is not None and text != (self.get(card_id).text or ""):
            revision = set_card_text(
                archive,
                card_id,
                text,
                updater_id=editor.user_id,
                device_id=editor.device_id,
            )
            archive = revision[0].content
        if background_color is not None or position is not None:
            revision = edit_card(
                archive,
                card_id,
                updater_id=editor.user_id,
                device_id=editor.device_id,
                background_color=background_color,
                position=position,
            )
        elif archive is self._note.archive:
            raise ValueError("Specify text, a background color or position")
        self._note._apply(revision)
        return self.get(card_id)

    def connect(self, from_id: str, to_id: str) -> None:
        editor = self._note._identity()
        self._note._apply(
            connect_cards(
                self._note.archive,
                from_id,
                to_id,
                updater_id=editor.user_id,
                device_id=editor.device_id,
            )
        )

    def disconnect(self, from_id: str, to_id: str) -> None:
        editor = self._note._identity()
        self._note._apply(
            disconnect_cards(
                self._note.archive,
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
    ) -> Card:
        editor = self._note._identity()
        self._note._apply(
            nest_card(
                self._note.archive,
                card_id,
                parent_id,
                updater_id=editor.user_id,
                device_id=editor.device_id,
                position=position,
                scale=scale,
            )
        )
        return self.get(card_id)

    def duplicate(self, card_id: str, *, position: tuple[float, float]) -> Card:
        editor = self._note._identity()
        return self._new_card(
            duplicate_card(
                self._note.archive,
                card_id,
                updater_id=editor.user_id,
                device_id=editor.device_id,
                position=position,
            )
        )

    def delete(self, card_id: str) -> None:
        editor = self._note._identity()
        self._note._apply(
            delete_card(
                self._note.archive,
                card_id,
                updater_id=editor.user_id,
                device_id=editor.device_id,
            )
        )

    def add_asset(
        self,
        asset_id: str,
        *,
        kind: Literal["picture", "pdf", "thinking_tool", "audio"],
        extension: str,
        position: tuple[float, float],
        size: tuple[float, float] = (1024, 768),
        duration: float = 5,
        page_index: int = 0,
    ) -> Card:
        editor = self._note._identity()
        return self._new_card(
            add_asset_card(
                self._note.archive,
                asset_id,
                kind=kind,
                extension=extension,
                author_id=editor.user_id,
                author_name=editor.display_name,
                device_id=editor.device_id,
                position=position,
                size=size,
                duration=duration,
                page_index=page_index,
            )
        )

    def add_photo(self, image: bytes, *, position: tuple[float, float]) -> Card:
        """Upload a photo and add its card locally; save the note separately."""
        editor = self._note._identity()
        return self._new_card(
            add_photo_card(
                self._note._api,
                self._note.archive,
                image,
                author_id=editor.user_id,
                author_name=editor.display_name,
                device_id=editor.device_id,
                position=position,
            )
        )

    def add_quiz(
        self,
        quiz_id: str,
        *,
        preset: Literal["test", "survey"],
        position: tuple[float, float],
    ) -> Card:
        editor = self._note._identity()
        return self._new_card(
            add_quiz_card(
                self._note._api,
                self._note.archive,
                quiz_id,
                preset=preset,
                author_id=editor.user_id,
                author_name=editor.display_name,
                device_id=editor.device_id,
                position=position,
            )
        )

    def add_recording(
        self,
        card_id: str,
        audio: bytes,
        *,
        format: Literal["wav", "webm"] = "wav",
        duration: float | None = None,
        replace: bool = False,
    ) -> Card:
        """Upload recording assets and attach them to a local card."""
        editor = self._note._identity()
        self._note._apply(
            add_card_recording(
                self._note._api,
                self._note.archive,
                card_id,
                audio,
                updater_id=editor.user_id,
                device_id=editor.device_id,
                format=format,
                duration=duration,
                replace=replace,
            )
        )
        return self.get(card_id)

    def add_stroke(
        self,
        card_id: str,
        points: Iterable[tuple[float, float] | tuple[float, float, float]],
        color: str,
        width: float,
        *,
        tool: Literal["pencil", "pen", "brush"] = "pencil",
    ) -> Card:
        """Upload drawing assets and attach them to a local card."""
        editor = self._note._identity()
        self._note._apply(
            add_stroke(
                self._note._api,
                self._note.archive,
                card_id,
                points,
                color,
                width,
                updater_id=editor.user_id,
                device_id=editor.device_id,
                tool=tool,
            )
        )
        return self.get(card_id)

    def download_asset(
        self,
        card_id: str,
        *,
        source: Literal[
            "content", "drawn", "annotations", "naration", "bgm"
        ] = "content",
    ) -> bytes:
        return download_card_asset(
            self._note._api, self._note.archive, card_id, source=source
        )

    def render(
        self,
        card_id: str,
        *,
        fetch_assets: bool = False,
        font_path: str | Path | None = None,
        max_size: int = 1024,
    ) -> Image:
        return _renderer.render_card(
            self._note.archive,
            card_id,
            self._note._api if fetch_assets else None,
            font_path=font_path,
            max_size=max_size,
        )
