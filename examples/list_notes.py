"""List notes in an accessible course or self-study (read-only)."""

import argparse

from loilonote import LoiLoNote


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--course-id", default="self-study")
    args = parser.parse_args()
    with LoiLoNote.from_cookies() as client:
        for note in client.notes.iter(args.course_id, max_items=20):
            print(note.id, note.name)


if __name__ == "__main__":
    main()
