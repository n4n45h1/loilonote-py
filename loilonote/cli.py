"""``lnpy`` command line interface.

Reads LOILO_COOKIE (or --cookie) for authentication. Write commands require
--allow-write; everything else is read-only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from .backup import write_backup
from .client import LoiLoNote
from .exceptions import LoiLoError


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lnpy",
        description="LoiLoNote School CLI (unofficial). Reads LOILO_COOKIE.",
    )
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument(
        "--allow-write",
        action="store_true",
        help="permit commands that modify notes",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="apply write commands locally without saving to the server",
    )
    # Repeat the global flags on every subcommand with SUPPRESS defaults so
    # they parse in either position without overwriting the global values.
    common = argparse.ArgumentParser(add_help=False)
    for flag in ("--json", "--allow-write", "--dry-run"):
        common.add_argument(flag, action="store_true", default=argparse.SUPPRESS)
    parents = {"parents": [common]}
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("courses", help="list courses", **parents)

    notes = sub.add_parser("notes", help="list notes", **parents)
    notes.add_argument("--course", help="course ID; defaults to self-study")

    assignments = sub.add_parser("assignments", help="list submission boxes", **parents)
    assignments.add_argument(
        "--unsubmitted", action="store_true", help="only unsubmitted boxes"
    )

    search = sub.add_parser("search", help="search notes", **parents)
    search.add_argument("query")

    export = sub.add_parser(
        "export", help="export a note as pdf, png or zip", **parents
    )
    export.add_argument("note_id")
    export.add_argument("--format", choices=["pdf", "png", "zip"], default="pdf")
    export.add_argument("-o", "--output", help="output path")
    export.add_argument("--course", help="course ID; defaults to self-study")
    export.add_argument(
        "--fetch-assets",
        action="store_true",
        help="download referenced images for rendering",
    )

    note = sub.add_parser("note", help="read or edit a note", **parents)
    note_sub = note.add_subparsers(dest="note_command", required=True)

    show = note_sub.add_parser("show", help="list a note's cards", **parents)
    show.add_argument("note_id")
    show.add_argument("--course", help="course ID; defaults to self-study")

    add_text = note_sub.add_parser(
        "add-text", help="add a text card (write)", **parents
    )
    add_text.add_argument("note_id")
    add_text.add_argument("text")
    add_text.add_argument("--course", help="course ID; defaults to self-study")
    add_text.add_argument("--font-size", type=float, default=30)
    add_text.add_argument("--text-color", default="#FF000000")

    set_text = note_sub.add_parser(
        "set-text", help="replace a card's text (write)", **parents
    )
    set_text.add_argument("note_id")
    set_text.add_argument("card", help="card ID or 0-based index")
    set_text.add_argument("text")
    set_text.add_argument("--course", help="course ID; defaults to self-study")

    delete = note_sub.add_parser("delete-card", help="delete a card (write)", **parents)
    delete.add_argument("note_id")
    delete.add_argument("card", help="card ID or 0-based index")
    delete.add_argument("--course", help="course ID; defaults to self-study")

    return parser


def _emit(args: argparse.Namespace, data: Any, human) -> None:
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        human()


def _client(args: argparse.Namespace) -> LoiLoNote:
    cookie = os.environ.get("LOILO_COOKIE")
    if not cookie:
        raise SystemExit(
            "LOILO_COOKIE is not set. Copy connect.sid from your browser's "
            "DevTools (Application > Cookies > https://loilonote.app) and export "
            'it as LOILO_COOKIE="connect.sid=...".'
        )
    return LoiLoNote.from_cookies(cookie)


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


def _resolve_card(cards, key: str):
    try:
        index = int(key)
    except ValueError:
        index = None
    if index is not None and 0 <= index < len(cards):
        return cards[index]
    return cards.get(key)


def _write_note(args, note_id, course, mutate) -> dict[str, Any]:
    if not args.allow_write:
        raise SystemExit(
            "This command modifies a note. Re-run with --allow-write to permit it."
        )
    scope = course or "self-study"
    with _client(args) as client:
        archive = client.notes.download(note_id)
        backup = write_backup(note_id, archive)
        print(f"backup: {backup}", file=sys.stderr)
        note = client.notes.get(note_id, course_id=scope, archive=archive)
        outcome = mutate(note)
        if args.dry_run:
            outcome = {**outcome, "dry_run": True}
            print("dry-run: changes were not saved", file=sys.stderr)
        else:
            note.save()
    return outcome


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "courses":
            with _client(args) as client:
                data = _all_courses(client)
            _emit(
                args,
                data,
                lambda: [
                    print(
                        f"{c['course_id']}\t{c['name']}"
                        + (f" ({c['closed']})" if c["closed"] else "")
                    )
                    for c in data
                ],
            )
        elif args.command == "notes":
            with _client(args) as client:
                notes = client.notes.list(args.course)
            data = [{"id": note.id, "name": note.name} for note in notes]
            _emit(args, data, lambda: [print(f"{n['id']}\t{n['name']}") for n in data])
        elif args.command == "assignments":
            rows = []
            with _client(args) as client:
                for course in _all_courses(client):
                    for box in client.assignments.list(course["course_id"]):
                        raw = box.raw
                        if args.unsubmitted and raw.get("submitted"):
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
            _emit(
                args,
                rows,
                lambda: [
                    print(
                        f"{r['course']}\t{r['title']}\t{r['expiry'] or ''}\t"
                        + ("submitted" if r["submitted"] else "unsubmitted")
                    )
                    for r in rows
                ],
            )
        elif args.command == "search":
            with _client(args) as client:
                hits = client.notes.search(args.query)
            data = [dict(hit.raw) for hit in hits]
            _emit(
                args,
                data,
                lambda: [
                    print(
                        f"{hit.raw.get('note_id') or hit.raw.get('id')}\t"
                        f"{hit.raw.get('title') or hit.raw.get('name')}"
                    )
                    for hit in hits
                ],
            )
        elif args.command == "export":
            with _client(args) as client:
                note = client.notes.get(
                    args.note_id, course_id=args.course or "self-study"
                )
                if args.format == "pdf":
                    content: bytes | None = note.pdf(fetch_assets=args.fetch_assets)
                    suffix = ".pdf"
                elif args.format == "png":
                    image = note.render(fetch_assets=args.fetch_assets)
                    content = None
                    suffix = ".png"
                else:
                    content = note.export()
                    suffix = ".zip"
            output = Path(args.output or f"{args.note_id}{suffix}")
            if args.format == "png":
                image.save(output, format="PNG")
            else:
                assert content is not None
                output.write_bytes(content)
            _emit(args, {"path": str(output)}, lambda: print(str(output)))
        elif args.command == "note":
            if args.note_command == "show":
                with _client(args) as client:
                    note = client.notes.get(
                        args.note_id, course_id=args.course or "self-study"
                    )
                    cards = [
                        {"index": i, "id": c.id, "kind": c.kind, "text": c.text}
                        for i, c in enumerate(note.cards)
                    ]
                _emit(
                    args,
                    cards,
                    lambda: [
                        print(f"{c['index']}\t{c['kind']}\t{(c['text'] or '')[:60]}")
                        for c in cards
                    ],
                )
            elif args.note_command == "add-text":
                outcome = _write_note(
                    args,
                    args.note_id,
                    args.course,
                    lambda note: {
                        "card_id": note.cards.add_text(
                            args.text,
                            font_size=args.font_size,
                            text_color=args.text_color,
                        ).id
                    },
                )
                _emit(args, outcome, lambda: print(f"added card {outcome['card_id']}"))
            elif args.note_command == "set-text":
                outcome = _write_note(
                    args,
                    args.note_id,
                    args.course,
                    lambda note: {
                        "card_id": note.cards.edit(
                            _resolve_card(note.cards, args.card).id, text=args.text
                        ).id
                    },
                )
                _emit(
                    args, outcome, lambda: print(f"updated card {outcome['card_id']}")
                )
            elif args.note_command == "delete-card":
                outcome = _write_note(
                    args,
                    args.note_id,
                    args.course,
                    lambda note: (
                        note.cards.delete(_resolve_card(note.cards, args.card).id),
                        {"deleted": True},
                    )[1],
                )
                _emit(args, outcome, lambda: print("deleted"))
        return 0
    except LoiLoError as error:
        print(f"lnpy: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
