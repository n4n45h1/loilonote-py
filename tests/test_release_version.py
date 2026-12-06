import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

import pytest


@pytest.mark.parametrize(
    ("tag", "expected_code", "message"),
    [
        ("v1.2.3", 0, "Release tag 'v1.2.3' matches wheel version '1.2.3'"),
        ("v1.2.4", 1, "Release tag 'v1.2.4' does not match wheel version '1.2.3'"),
    ],
)
def test_release_tag_must_match_wheel_version(tmp_path, tag, expected_code, message):
    wheel = tmp_path / "loilonote_py-1.2.3-py3-none-any.whl"
    with ZipFile(wheel, "w") as archive:
        archive.writestr("loilonote_py-1.2.3.dist-info/METADATA", "Version: 1.2.3\n")

    script = (
        Path(__file__).resolve().parents[1] / "scripts" / "check_release_version.py"
    )
    result = subprocess.run(
        [sys.executable, str(script), tag, str(wheel)], capture_output=True, text=True
    )

    assert result.returncode == expected_code
    assert message in (result.stdout if expected_code == 0 else result.stderr)
