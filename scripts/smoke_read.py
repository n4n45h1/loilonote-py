"""Opt-in, read-only SDK smoke check. Does not print account data."""

import argparse
import os

from loilonote import LoiLoError, LoiLoNote, Session


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdp", help="Use an existing signed-in local Chrome")
    args = parser.parse_args()
    try:
        client = (
            LoiLoNote.from_browser(args.cdp)
            if args.cdp
            else LoiLoNote(
                Session(
                    auth_token=os.getenv("LOILO_AUTH_TOKEN"),
                    cookie=os.getenv("LOILO_COOKIE"),
                )
            )
        )
        with client:
            courses = client.courses.list()
            print("OK courses.list")
            client.courses.list_closed_years()
            if not courses:
                print("SKIP course-dependent reads (no accessible course)")
                return 0
            course = client.courses.get(courses[0].id)
            notes = course.notes.list(max_items=1)
            client.shared_notes.list(course_id=course.id, limit=1)
            client.timeline.list(course.id, count=1)
            course.assignments.list(max_items=1)
            client.materials.list_shared_subjects(course.id)
            if folder := course.raw.get("course_root_document_group_id"):
                client.materials.get(folder)
            if notes:
                course.notes.headers(notes[0].id)
            print("OK course reads")
            return 0
    except (LoiLoError, ImportError) as error:
        print(f"FAIL {type(error).__name__}: {error}")
        return 1
    except (KeyError, TypeError, ValueError):
        print("FAIL invalid configuration or unexpected response shape")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
