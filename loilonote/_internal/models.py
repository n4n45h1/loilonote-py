"""Wire response schemas; not SDK resource models."""

from typing import Any, TypedDict

JSON = Any


class CoursePayload(TypedDict, total=False):
    course_id: int
    name: str
    subject_id: int
    course_root_document_group_id: int
    subject_root_document_group_id: int
    in_charge: bool
    course_start_at: str
    course_finish_at: str
    is_private: bool
    is_authorized: bool


class CourseGroupPayload(TypedDict, total=False):
    user_group_id: int
    user_group_name: str
    user_group_start_at: str
    user_group_finish_at: str
    courses: list[CoursePayload]


class NotePayload(TypedDict, total=False):
    id: int
    name: str
    user_id: int
    version: int
    last_device_id: str
    created_at: str
    updated_at: str
    viewer_permission: str
    is_shared: bool


class NotePagePayload(TypedDict, total=False):
    notes: list[NotePayload]
    next_page_key: str | None


class SharedNotePagePayload(TypedDict, total=False):
    entities: list[dict[str, JSON]]
    next_page_key: str | None


class TimelineEntryPayload(TypedDict, total=False):
    type: str
    timestamp: str | int
    share: dict[str, JSON]
    reply: dict[str, JSON]
    assignment: dict[str, JSON]
    submission: dict[str, JSON]


class TimelinePagePayload(TypedDict, total=False):
    entries: list[TimelineEntryPayload]
    read_position: int


class SubmissionPagePayload(TypedDict, total=False):
    submissions: list[dict[str, JSON]]
    next_page_key: str | None


class MaterialFolderPayload(TypedDict, total=False):
    id: int
    name: str | None
    parent_id: int | None
    root_id: int
    root_group_type: int
    trash: bool
    ancestor_trash: bool
    documents: list[dict[str, JSON]]
    subfolders: list[dict[str, JSON]]
