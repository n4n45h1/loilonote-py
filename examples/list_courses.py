"""List accessible courses using the local LOILO_COOKIE (read-only)."""

from loilonote import LoiLoNote


def main() -> None:
    with LoiLoNote.from_cookies() as client:
        for course in client.courses.list():
            print(course.name)


if __name__ == "__main__":
    main()
