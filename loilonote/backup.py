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


def write_backup(
    note_id: Identifier,
    data: bytes,
    *,
    directory: Path | None = None,
) -> Path:
    """Write archive bytes into the backup directory with owner-only permissions.

    Never overwrites an existing backup: same-second writes get a numeric suffix.
    Returns the backup path.
    """
    target_dir = directory or backup_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for counter in range(100):
        suffix = "" if counter == 0 else f"-{counter}"
        target = target_dir / f"{note_id}-{stamp}{suffix}.lnnote"
        try:
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            continue
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        return target
    raise FileExistsError(f"too many backups for note {note_id} at {stamp}")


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
    return write_backup(note_id, client.notes.download(note_id), directory=directory)
