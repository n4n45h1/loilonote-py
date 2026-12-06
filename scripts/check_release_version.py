from email.parser import BytesHeaderParser
from sys import argv
from zipfile import ZipFile


def check_release_version(tag: str, wheel: str) -> None:
    with ZipFile(wheel) as archive:
        metadata = [
            name for name in archive.namelist() if name.endswith(".dist-info/METADATA")
        ]
        if len(metadata) != 1:
            raise SystemExit("Expected exactly one METADATA file in the wheel")
        version = BytesHeaderParser().parsebytes(archive.read(metadata[0]))["Version"]

    if not version:
        raise SystemExit("Wheel METADATA has no Version field")
    if tag != f"v{version}":
        raise SystemExit(
            f"Release tag {tag!r} does not match wheel version {version!r}"
        )
    print(f"Release tag {tag!r} matches wheel version {version!r}")


if __name__ == "__main__":
    check_release_version(*argv[1:])
