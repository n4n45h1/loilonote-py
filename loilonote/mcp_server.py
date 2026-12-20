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


def list_courses() -> list[dict[str, Any]]:
    """List all courses including closed years."""
    with _client() as client:
        return _all_courses(client)


def list_notes(course_id: str | int | None = None) -> list[dict[str, Any]]:
    """List notes in a course, or self-study notes when omitted."""
    with _client() as client:
        return [
            {"id": note.id, "name": note.name} for note in client.notes.list(course_id)
        ]


def list_assignments(unsubmitted: bool = False) -> list[dict[str, Any]]:
    """List submission boxes across all courses, newest first."""
    rows = []
    with _client() as client:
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
    with _client() as client:
        return [dict(hit.raw) for hit in client.notes.search(query)]


def list_cards(note_id: str, course_id: str = "self-study") -> list[dict[str, Any]]:
    """List a note's cards with 0-based indexes used by the write tools."""
    with _client() as client:
        note = client.notes.get(note_id, course_id=course_id)
        return [
            {"index": i, "id": c.id, "kind": c.kind, "text": c.text}
            for i, c in enumerate(note.cards)
        ]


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
    with _client() as client:
        note = client.notes.get(note_id, course_id=course_id)
        if format == "png":
            note.render(fetch_assets=fetch_assets).save(output, format="PNG")
        elif format == "pdf":
            output.write_bytes(note.pdf(fetch_assets=fetch_assets))
        else:
            output.write_bytes(note.export())
    return str(output)


def _write_note(note_id, course_id, mutate, *, dry_run: bool = False) -> dict[str, Any]:
    if not _allow_write:
        raise LoiLoError(_WRITE_ERROR)
    with _client() as client:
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
    """Add a text card to a note. Write tool: requires --allow-write.

    The note is backed up first; with dry_run the change is not saved."""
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


READ_TOOLS = [
    list_courses,
    list_notes,
    list_assignments,
    search_notes,
    list_cards,
    export_note,
]
WRITE_TOOLS = [add_text_card, set_card_text, delete_card]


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
