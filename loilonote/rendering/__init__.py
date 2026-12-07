"""Offline rendering of supported note archives."""

from collections.abc import Iterable, Mapping
from pathlib import Path

from PIL.Image import Image

from . import _renderer


def render_card(
    archive: bytes,
    card_id: str,
    *,
    assets: Mapping[str, bytes] | None = None,
    font_path: str | Path | None = None,
    max_size: int = 1024,
) -> Image:
    return _renderer.render_card(
        archive, card_id, assets=assets, font_path=font_path, max_size=max_size
    )


def render_note(
    archive: bytes,
    *,
    assets: Mapping[str, bytes] | None = None,
    font_path: str | Path | None = None,
    max_size: int = 1600,
) -> Image:
    return _renderer.render_note(
        archive, assets=assets, font_path=font_path, max_size=max_size
    )


def render_note_pdf(
    archive: bytes,
    *,
    card_ids: Iterable[str] | None = None,
    assets: Mapping[str, bytes] | None = None,
    font_path: str | Path | None = None,
    max_size: int = 1024,
) -> bytes:
    return _renderer.render_note_pdf(
        archive,
        card_ids=card_ids,
        assets=assets,
        font_path=font_path,
        max_size=max_size,
    )


__all__ = ["render_card", "render_note", "render_note_pdf"]
