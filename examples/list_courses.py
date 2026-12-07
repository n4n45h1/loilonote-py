"""List accessible courses using the local LOILO_COOKIE (read-only)."""

from loilonote import LoiLoNote


def main() -> None:
    with LoiLoNote.from_cookies() as loilo:
        for group in loilo.list_courses():
            for course in group.get("courses", []):
                print(course["name"])


if __name__ == "__main__":
    main()
