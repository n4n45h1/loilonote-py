"""Automatic note backups before writes, shared by the CLI and MCP server."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

from .client import LoiLoNote
from .models import Identifier

DEFAULT_BACKUP_DIR = Path.home() / ".loilonote-py" / "backups"


def backup_dir() -> Path:
    override = os.environ.get("LOILO_BACKUP_DIR")
    return Path(override) if override else DEFAULT_BACKUP_DIR


def backup_note(
    client: LoiLoNote,
    note_id: Identifier,
    *,
    course_id: Identifier | None = "self-study",
    directory: Path | None = None,
) -> Path:
    """Download the current server archive of a note into the backup directory.

    Backs up the note file itself; referenced assets stay on the server and
    are not duplicated. Returns the backup path.
    """
    target_dir = directory or backup_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = target_dir / f"{note_id}-{stamp}.lnnote"
    target.write_bytes(client.notes.download(note_id))
    return target
