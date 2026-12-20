"""MCP server exposing the SDK to AI agents over stdio.

Run with ``python -m loilonote.mcp_server`` or the ``lnpy-mcp`` script.
Authentication reads LOILO_COOKIE. Write tools are only registered when
``--allow-write`` is passed or LOILO_ALLOW_WRITE=1 is set.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any

from .backup import write_backup
from .client import LoiLoNote
from .exceptions import LoiLoError

try:
    from mcp.server.fastmcp import FastMCP
except ImportError:  # pragma: no cover - optional dependency
    FastMCP = None

_WRITE_ERROR = (
    "Write tools are disabled. Restart the server with --allow-write "
    "or set LOILO_ALLOW_WRITE=1 to permit note modifications."
)

_allow_write = False
_client_instance: LoiLoNote | None = None


def _client() -> LoiLoNote:
    """Return the server-lifetime client, creating it lazily.

    The instance is shared across tool calls and intentionally never closed:
    closing it per call would break subsequent calls.
    """
    global _client_instance
    if _client_instance is None:
        cookie = os.environ.get("LOILO_COOKIE")
        if not cookie:
            raise LoiLoError(
                "LOILO_COOKIE is not set. Copy connect.sid from your browser's "
                "DevTools and export it as LOILO_COOKIE."
            )
        _client_instance = LoiLoNote.from_cookies(cookie)
    return _client_instance


def _all_courses(client: LoiLoNote) -> list[dict[str, Any]]:
    result = [
        {"course_id": course.id, "name": course.name, "closed": None}
        for course in client.courses.list()
    ]
    years = client.courses.list_closed_years()
    for year in years.get("years", []) if isinstance(years, dict) else []:
        groups = client.courses.list_closed(year)
        for group in groups if isinstance(groups, list) else []:
            for course in group.get("courses", []):
                result.append(
                    {
                        "course_id": course.get("course_id"),
                        "name": course.get("name"),
                        "closed": year,
                    }
                )
    return result


def _resolve_card(cards, key: str | int):
    try:
        index = int(key)
    except (ValueError, TypeError):
        index = None
    if index is not None and 0 <= index < len(cards):
        return cards[index]
    return cards.get(key)


def _read_note(note_id: str | int, course_id: str | int):
    return _client().notes.get(note_id, course_id=course_id)


# --- read tools -----------------------------------------------------------


def list_courses() -> list[dict[str, Any]]:
    """List all courses including closed years."""
    return _all_courses(_client())


def list_notes(course_id: str | int | None = None) -> list[dict[str, Any]]:
    """List notes in a course, or self-study notes when omitted."""
    return [
        {"id": note.id, "name": note.name} for note in _client().notes.list(course_id)
    ]


def list_assignments(unsubmitted: bool = False) -> list[dict[str, Any]]:
    """List submission boxes across all courses, newest first."""
    client = _client()
    rows = []
    for course in _all_courses(client):
        if course["course_id"] is None:
            continue
        for box in client.assignments.list(course["course_id"]):
            raw = box.raw
            if unsubmitted and raw.get("submitted"):
                continue
            rows.append(
                {
                    "course": course["name"],
                    "id": raw.get("id"),
                    "title": raw.get("message"),
                    "expiry": raw.get("expiry"),
                    "submitted": raw.get("submitted"),
                }
            )
    return rows


def search_notes(query: str) -> list[dict[str, Any]]:
    """Full-text search across notes."""
    return [dict(hit.raw) for hit in _client().notes.search(query)]


def list_cards(note_id: str, course_id: str = "self-study") -> list[dict[str, Any]]:
    """List a note's cards with 0-based indexes used by the write tools."""
    note = _read_note(note_id, course_id)
    return [
        {"index": i, "id": c.id, "kind": c.kind, "text": c.text}
        for i, c in enumerate(note.cards)
    ]


def inspect_note(note_id: str, course_id: str = "self-study") -> dict[str, Any]:
    """Detailed note information: name, version, card count, plain text."""
    note = _read_note(note_id, course_id)
    return {
        "id": note.id,
        "name": note.name,
        "version": note.version,
        "card_count": len(note.cards),
        "kinds": sorted({c.kind or "unknown" for c in note.cards}),
        "text": note.text,
    }


def list_timeline(course_id: str | int, count: int = 20) -> Any:
    """List a course's timeline entries (materials shared by teachers)."""
    return _client().timeline.list(course_id, count=count)


def list_materials(group_id: str | int) -> dict[str, Any]:
    """List a material folder's documents and subfolders."""
    folder = _client().materials.get(group_id)
    return {
        "documents": [dict(d.raw) for d in folder.documents],
        "subfolders": [dict(f.raw) for f in folder.subfolders],
    }


def search_materials(query: str) -> dict[str, Any]:
    """Search the materials box."""
    results = _client().materials.search(query)
    return {
        "documents": [dict(d.raw) for d in results.documents],
        "subfolders": [dict(f.raw) for f in results.subfolders],
    }


def download_material(document_id: str | int, output_path: str) -> str:
    """Download a material document into output_path; returns the path."""
    output = Path(output_path)
    if output.exists():
        raise ValueError(f"Refusing to overwrite existing file: {output}")
    output.write_bytes(_client().materials.download(document_id))
    return str(output)


def export_note(
    note_id: str | int,
    output_path: str,
    format: str = "pdf",
    course_id: str | int = "self-study",
    fetch_assets: bool = False,
) -> str:
    """Export a note as pdf, png or zip into output_path; returns the path."""
    if format not in ("pdf", "png", "zip"):
        raise ValueError("format must be pdf, png or zip")
    output = Path(output_path)
    if output.exists():
        raise ValueError(f"Refusing to overwrite existing file: {output}")
    note = _read_note(note_id, course_id)
    if format == "png":
        note.render(fetch_assets=fetch_assets).save(output, format="PNG")
    elif format == "pdf":
        output.write_bytes(note.pdf(fetch_assets=fetch_assets))
    else:
        output.write_bytes(note.export())
    return str(output)


# --- write tools ----------------------------------------------------------


def _write_note(note_id, course_id, mutate, *, dry_run: bool = False) -> dict[str, Any]:
    if not _allow_write:
        raise LoiLoError(_WRITE_ERROR)
    client = _client()
    archive = client.notes.download(note_id)
    backup = write_backup(note_id, archive)
    note = client.notes.get(note_id, course_id=course_id, archive=archive)
    outcome = mutate(note)
    outcome["backup"] = str(backup)
    if dry_run:
        outcome["dry_run"] = True
    else:
        note.save()
    return outcome


def add_text_card(
    note_id: str | int,
    text: str,
    course_id: str | int = "self-study",
    font_size: float = 30,
    text_color: str = "#FF000000",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Add a text card to a note. Write tool: requires --allow-write."""
    return _write_note(
        note_id,
        course_id,
        lambda note: {
            "card_id": note.cards.add_text(
                text, font_size=font_size, text_color=text_color
            ).id
        },
        dry_run=dry_run,
    )


def set_card_text(
    note_id: str | int,
    card: str | int,
    text: str,
    course_id: str | int = "self-study",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Replace a card's text keeping formatting. Write tool: requires --allow-write.

    ``card`` is the 0-based index from list_cards or a card ID."""
    return _write_note(
        note_id,
        course_id,
        lambda note: {
            "card_id": note.cards.edit(_resolve_card(note.cards, card).id, text=text).id
        },
        dry_run=dry_run,
    )


def delete_card(
    note_id: str | int,
    card: str | int,
    course_id: str | int = "self-study",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Delete a card. Write tool: requires --allow-write."""
    return _write_note(
        note_id,
        course_id,
        lambda note: (
            note.cards.delete(_resolve_card(note.cards, card).id),
            {"deleted": True},
        )[1],
        dry_run=dry_run,
    )


def move_card(
    note_id: str | int,
    card: str | int,
    x: float,
    y: float,
    course_id: str | int = "self-study",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Move a card to new center coordinates. Write tool: requires --allow-write."""
    return _write_note(
        note_id,
        course_id,
        lambda note: {
            "card_id": note.cards.edit(
                _resolve_card(note.cards, card).id, position=(x, y)
            ).id
        },
        dry_run=dry_run,
    )


def set_card_color(
    note_id: str | int,
    card: str | int,
    background_color: str,
    course_id: str | int = "self-study",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Set a card's background color (#AARRGGBB). Write tool: requires --allow-write."""
    return _write_note(
        note_id,
        course_id,
        lambda note: {
            "card_id": note.cards.edit(
                _resolve_card(note.cards, card).id, background_color=background_color
            ).id
        },
        dry_run=dry_run,
    )


def duplicate_card(
    note_id: str | int,
    card: str | int,
    x: float,
    y: float,
    course_id: str | int = "self-study",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Duplicate a card at new center coordinates. Write tool: requires --allow-write."""
    return _write_note(
        note_id,
        course_id,
        lambda note: {
            "card_id": note.cards.duplicate(
                _resolve_card(note.cards, card).id, position=(x, y)
            ).id
        },
        dry_run=dry_run,
    )


def connect_cards(
    note_id: str | int,
    from_card: str | int,
    to_card: str | int,
    course_id: str | int = "self-study",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Connect two cards. Write tool: requires --allow-write."""

    def mutate(note):
        cards = note.cards
        cards.connect(
            _resolve_card(cards, from_card).id, _resolve_card(cards, to_card).id
        )
        return {"connected": True}

    return _write_note(note_id, course_id, mutate, dry_run=dry_run)


def get_note_markdown(note_id: str, course_id: str = "self-study") -> str:
    """Export a note's text cards as Markdown with bold and heading sizes."""
    from .markdown import note_to_markdown

    return note_to_markdown(_read_note(note_id, course_id))


def add_markdown(
    note_id: str | int,
    markdown: str,
    course_id: str | int = "self-study",
    x: float = 24,
    y: float = 24,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Append Markdown as a stack of formatted text cards. Write tool: requires --allow-write.

    Headings become larger text and ``**bold**`` becomes real bold formatting."""
    return _write_note(
        note_id,
        course_id,
        lambda note: {
            "card_ids": [
                card.id for card in note.cards.add_markdown(markdown, x=x, y=y)
            ]
        },
        dry_run=dry_run,
    )


def rename_note(
    note_id: str | int,
    name: str,
    course_id: str | int = "self-study",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Rename a note. Write tool: requires --allow-write."""
    if not _allow_write:
        raise LoiLoError(_WRITE_ERROR)
    if dry_run:
        return {"id": note_id, "name": name, "dry_run": True}
    _client().notes.rename(note_id, name=name)
    return {"id": note_id, "name": name}


READ_TOOLS = [
    list_courses,
    list_notes,
    list_assignments,
    search_notes,
    list_cards,
    inspect_note,
    list_timeline,
    list_materials,
    search_materials,
    download_material,
    export_note,
    get_note_markdown,
]
WRITE_TOOLS = [
    add_text_card,
    set_card_text,
    delete_card,
    move_card,
    set_card_color,
    duplicate_card,
    connect_cards,
    add_markdown,
    rename_note,
]


def build_server(*, allow_write: bool = False):
    if FastMCP is None:
        raise LoiLoError(
            "The mcp package is not installed. Install with: pip install loilonote-py[mcp]"
        )
    global _allow_write
    _allow_write = allow_write
    server = FastMCP("loilonote")
    for tool in READ_TOOLS:
        server.add_tool(tool)
    if allow_write:
        for tool in WRITE_TOOLS:
            server.add_tool(tool)
    return server


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="lnpy-mcp",
        description="LoiLoNote MCP server (stdio). Reads LOILO_COOKIE.",
    )
    parser.add_argument(
        "--allow-write",
        action="store_true",
        help="register tools that modify notes",
    )
    args = parser.parse_args(argv)
    build_server(
        allow_write=args.allow_write or os.environ.get("LOILO_ALLOW_WRITE") == "1"
    ).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
