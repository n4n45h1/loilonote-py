import os
import stat

from loilonote.backup import write_backup


def test_backup_is_owner_only(tmp_path):
    target = write_backup(7, b"data", directory=tmp_path)
    mode = stat.S_IMODE(os.stat(target).st_mode)
    assert mode == 0o600


def test_same_second_backups_do_not_overwrite(tmp_path):
    first = write_backup(7, b"first", directory=tmp_path)
    second = write_backup(7, b"second", directory=tmp_path)
    assert first != second
    assert first.read_bytes() == b"first"
    assert second.read_bytes() == b"second"
