"""Opt-in, read-only live smoke check. Does not print account data."""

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
        with client as loilo:
            groups = loilo.list_courses()
            print("OK courses/v3")
            loilo.list_closed_years()
            print("OK courses/ended")
            course = next(
                (item for group in groups for item in group.get("courses", [])), None
            )
            if not course:
                print("SKIP course-dependent reads (no accessible course)")
                return 0
            course_id = course["course_id"]
            loilo.get_course(course_id)
            print("OK course detail")
            notes = loilo.list_notes(course_id=course_id, limit=1)
            print("OK notes/v2")
            loilo.list_shared_notes(course_id=course_id, limit=1)
            print("OK notes/shared/v3")
            loilo.list_timeline(course_id, count=1)
            print("OK timeline_entries")
            loilo.list_submissions(course_id)
            print("OK submissions/v2")
            loilo.list_shared_material_subjects(course_id)
            print("OK document_group_shared_subjects")
            if folder := course.get("course_root_document_group_id"):
                loilo.get_material_folder(folder)
                print("OK document group contents")
            if items := notes.get("notes"):
                loilo.get_note_headers(items[0]["id"])
                print("OK note HEAD")
            return 0
    except (LoiLoError, ImportError) as error:
        print(f"FAIL {type(error).__name__}: {error}")
        return 1
    except (KeyError, TypeError, ValueError):
        print("FAIL invalid configuration or unexpected response shape")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
