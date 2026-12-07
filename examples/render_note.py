"""Render a saved .lnnote archive to a local image without network access."""

import argparse
from pathlib import Path

from loilonote.rendering import render_note


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    render_note(args.archive.read_bytes()).save(args.output)


if __name__ == "__main__":
    main()
