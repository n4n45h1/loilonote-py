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

    inspect = note_sub.add_parser("inspect", help="detailed note info", **parents)
    inspect.add_argument("note_id")
    inspect.add_argument("--course", help="course ID; defaults to self-study")

    rename = note_sub.add_parser("rename", help="rename a note (write)", **parents)
    rename.add_argument("note_id")
    rename.add_argument("name")

    duplicate = note_sub.add_parser(
        "duplicate-card", help="duplicate a card (write)", **parents
    )
    duplicate.add_argument("note_id")
    duplicate.add_argument("card", help="card ID or 0-based index")
    duplicate.add_argument("--x", type=float, required=True)
    duplicate.add_argument("--y", type=float, required=True)
    duplicate.add_argument("--course", help="course ID; defaults to self-study")

    move = note_sub.add_parser("move-card", help="move a card (write)", **parents)
    move.add_argument("note_id")
    move.add_argument("card", help="card ID or 0-based index")
    move.add_argument("--x", type=float, required=True)
    move.add_argument("--y", type=float, required=True)
    move.add_argument("--course", help="course ID; defaults to self-study")

    color = note_sub.add_parser(
        "set-color", help="set a card background color (write)", **parents
    )
    color.add_argument("note_id")
    color.add_argument("card", help="card ID or 0-based index")
    color.add_argument("color", help="#AARRGGBB")
    color.add_argument("--course", help="course ID; defaults to self-study")

    connect = note_sub.add_parser(
        "connect", help="connect two cards (write)", **parents
    )
    connect.add_argument("note_id")
    connect.add_argument("from_card", help="card ID or 0-based index")
    connect.add_argument("to_card", help="card ID or 0-based index")
    connect.add_argument("--course", help="course ID; defaults to self-study")

    diff = note_sub.add_parser(
        "diff", help="compare two local .lnnote files (offline)", **parents
    )
    diff.add_argument("old_file")
    diff.add_argument("new_file")

    export_md = note_sub.add_parser(
        "export-md", help="export a note's text as Markdown", **parents
    )
    export_md.add_argument("note_id")
    export_md.add_argument("--course", help="course ID; defaults to self-study")
    export_md.add_argument("-o", "--output", help="output path; defaults to stdout")

    import_md = note_sub.add_parser(
        "import-md", help="append Markdown as cards (write)", **parents
    )
    import_md.add_argument("note_id")
    import_md.add_argument("file", help="Markdown file to import")
    import_md.add_argument("--course", help="course ID; defaults to self-study")
    import_md.add_argument("--x", type=float, default=24)
    import_md.add_argument("--y", type=float, default=24)

    backup = sub.add_parser(
        "backup", help="download notes as .lnnote backups", **parents
    )
    backup.add_argument("--course", help="course ID; defaults to self-study")
    backup.add_argument(
        "--all", action="store_true", help="back up notes of every course"
    )

    materials = sub.add_parser("materials", help="materials box", **parents)
    mat_sub = materials.add_subparsers(dest="materials_command", required=True)

    mat_list = mat_sub.add_parser("list", help="list a material folder", **parents)
    mat_list.add_argument("group_id")

    mat_download = mat_sub.add_parser(
        "download", help="download a material document", **parents
    )
    mat_download.add_argument("document_id")
    mat_download.add_argument("-o", "--output", help="output path")

    return parser


def _card_texts(path: Path) -> dict[str, str]:
    """Map card ID to text for every card in a local .lnnote archive."""
    import zipfile

    with zipfile.ZipFile(path) as archive:
        body = json.loads(archive.read("body"))
    texts: dict[str, str] = {}

    def walk(node):
        if isinstance(node, dict):
            card_id = node.get("id")
            if card_id is not None:
                gadgets = node.get("gadgets")
                if isinstance(gadgets, dict):
                    title = gadgets.get("title")
                    if isinstance(title, dict) and isinstance(title.get("text"), str):
                        texts[str(card_id)] = title["text"]
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(body.get("data", {}))
    return texts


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
            elif args.note_command == "inspect":
                with _client(args) as client:
                    note = client.notes.get(
                        args.note_id, course_id=args.course or "self-study"
                    )
                    data = {
                        "id": note.id,
                        "name": note.name,
                        "version": note.version,
                        "card_count": len(note.cards),
                        "kinds": sorted({c.kind or "unknown" for c in note.cards}),
                        "text": note.text,
                    }

                def human():
                    print(
                        f"{data['name']} (id {data['id']}, version {data['version']}, "
                        f"{data['card_count']} cards: {', '.join(data['kinds']) or 'none'})"
                    )
                    if data["text"]:
                        print(data["text"])

                _emit(args, data, human)
            elif args.note_command == "rename":
                if not args.allow_write:
                    raise SystemExit(
                        "This command modifies a note. Re-run with --allow-write to permit it."
                    )
                if args.dry_run:
                    outcome = {"id": args.note_id, "name": args.name, "dry_run": True}
                    print("dry-run: changes were not saved", file=sys.stderr)
                else:
                    with _client(args) as client:
                        client.notes.rename(args.note_id, name=args.name)
                    outcome = {"id": args.note_id, "name": args.name}
                _emit(args, outcome, lambda: print(f"renamed to {args.name}"))
            elif args.note_command == "duplicate-card":
                outcome = _write_note(
                    args,
                    args.note_id,
                    args.course,
                    lambda note: {
                        "card_id": note.cards.duplicate(
                            _resolve_card(note.cards, args.card).id,
                            position=(args.x, args.y),
                        ).id
                    },
                )
                _emit(
                    args,
                    outcome,
                    lambda: print(f"duplicated as card {outcome['card_id']}"),
                )
            elif args.note_command == "move-card":
                outcome = _write_note(
                    args,
                    args.note_id,
                    args.course,
                    lambda note: {
                        "card_id": note.cards.edit(
                            _resolve_card(note.cards, args.card).id,
                            position=(args.x, args.y),
                        ).id
                    },
                )
                _emit(args, outcome, lambda: print(f"moved card {outcome['card_id']}"))
            elif args.note_command == "set-color":
                outcome = _write_note(
                    args,
                    args.note_id,
                    args.course,
                    lambda note: {
                        "card_id": note.cards.edit(
                            _resolve_card(note.cards, args.card).id,
                            background_color=args.color,
                        ).id
                    },
                )
                _emit(
                    args, outcome, lambda: print(f"recolored card {outcome['card_id']}")
                )
            elif args.note_command == "connect":
                outcome = _write_note(
                    args,
                    args.note_id,
                    args.course,
                    lambda note: (
                        note.cards.connect(
                            _resolve_card(note.cards, args.from_card).id,
                            _resolve_card(note.cards, args.to_card).id,
                        ),
                        {"connected": True},
                    )[1],
                )
                _emit(args, outcome, lambda: print("connected"))
            elif args.note_command == "diff":
                old_cards = _card_texts(Path(args.old_file))
                new_cards = _card_texts(Path(args.new_file))
                added = sorted(set(new_cards) - set(old_cards))
                removed = sorted(set(old_cards) - set(new_cards))
                changed = sorted(
                    key
                    for key in set(old_cards) & set(new_cards)
                    if old_cards[key] != new_cards[key]
                )
                data = {
                    "added": [{"id": k, "text": new_cards[k]} for k in added],
                    "removed": [{"id": k, "text": old_cards[k]} for k in removed],
                    "changed": [
                        {"id": k, "old": old_cards[k], "new": new_cards[k]}
                        for k in changed
                    ],
                }

                def human():
                    for item in data["added"]:
                        print(f"+ {(item['text'] or '')[:60]}")
                    for item in data["removed"]:
                        print(f"- {(item['text'] or '')[:60]}")
                    for item in data["changed"]:
                        print(
                            f"~ {(item['old'] or '')[:60]} -> {(item['new'] or '')[:60]}"
                        )
                    if not (data["added"] or data["removed"] or data["changed"]):
                        print("no differences")

                _emit(args, data, human)
            elif args.note_command == "export-md":
                from .markdown import note_to_markdown

                with _client(args) as client:
                    note = client.notes.get(
                        args.note_id, course_id=args.course or "self-study"
                    )
                    md = note_to_markdown(note)
                if args.output:
                    Path(args.output).write_text(md, encoding="utf-8")
                    _emit(args, {"path": args.output}, lambda: print(args.output))
                elif args.json:
                    _emit(args, {"markdown": md}, lambda: None)
                else:
                    print(md)
            elif args.note_command == "import-md":
                md = Path(args.file).read_text(encoding="utf-8")
                outcome = _write_note(
                    args,
                    args.note_id,
                    args.course,
                    lambda note: {
                        "card_ids": [
                            card.id
                            for card in note.cards.add_markdown(md, x=args.x, y=args.y)
                        ]
                    },
                )
                count = len(outcome["card_ids"])
                _emit(args, outcome, lambda: print(f"added {count} cards"))
        elif args.command == "backup":
            with _client(args) as client:
                if args.all:
                    targets = [
                        (course["course_id"], course["name"])
                        for course in _all_courses(client)
                        if course["course_id"] is not None
                    ]
                    targets.append((None, "self-study"))
                elif args.course:
                    targets = [(args.course, args.course)]
                else:
                    targets = [(None, "self-study")]
                written = []
                for course_id, label in targets:
                    for note in client.notes.list(course_id):
                        path = write_backup(note.id, client.notes.download(note.id))
                        written.append(
                            {"id": note.id, "name": note.name, "path": str(path)}
                        )
            _emit(
                args,
                written,
                lambda: [
                    print(f"{w['id']}\t{w['name']}\t{w['path']}") for w in written
                ],
            )
        elif args.command == "materials":
            if args.materials_command == "list":
                with _client(args) as client:
                    folder = client.materials.get(args.group_id)
                    data = {
                        "documents": [dict(d.raw) for d in folder.documents],
                        "subfolders": [dict(f.raw) for f in folder.subfolders],
                    }
                _emit(
                    args,
                    data,
                    lambda: (
                        [
                            print(
                                f"doc\t{d.raw.get('id')}\t{d.raw.get('name') or d.raw.get('title')}"
                            )
                            for d in folder.documents
                        ]
                        + [
                            print(
                                f"dir\t{f.raw.get('id')}\t{f.raw.get('name') or f.raw.get('title')}"
                            )
                            for f in folder.subfolders
                        ]
                    ),
                )
            elif args.materials_command == "download":
                with _client(args) as client:
                    content = client.materials.download(args.document_id)
                output = Path(args.output or str(args.document_id))
                if output.exists():
                    raise SystemExit(f"Refusing to overwrite existing file: {output}")
                output.write_bytes(content)
                _emit(args, {"path": str(output)}, lambda: print(str(output)))
        return 0
    except LoiLoError as error:
        print(f"lnpy: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
