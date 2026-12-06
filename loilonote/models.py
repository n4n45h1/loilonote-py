from dataclasses import dataclass, field
from typing import Any, TypedDict

JSON = Any
Identifier = int | str


class Course(TypedDict, total=False):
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


class CourseGroup(TypedDict, total=False):
    user_group_id: int
    user_group_name: str
    user_group_start_at: str
    user_group_finish_at: str
    courses: list[Course]


class Note(TypedDict, total=False):
    id: int
    name: str
    user_id: int
    version: int
    last_device_id: str
    created_at: str
    updated_at: str
    viewer_permission: str
    is_shared: bool


class NotePage(TypedDict, total=False):
    notes: list[Note]
    next_page_key: str | None


class SharedNotePage(TypedDict, total=False):
    entities: list[dict[str, JSON]]
    next_page_key: str | None


class TimelineEntry(TypedDict, total=False):
    type: str
    timestamp: str | int
    share: dict[str, JSON]
    reply: dict[str, JSON]
    assignment: dict[str, JSON]
    submission: dict[str, JSON]


class TimelinePage(TypedDict, total=False):
    entries: list[TimelineEntry]
    read_position: int


class SubmissionPage(TypedDict, total=False):
    submissions: list[dict[str, JSON]]
    next_page_key: str | None


class MaterialFolder(TypedDict, total=False):
    id: int
    name: str | None
    parent_id: int | None
    root_id: int
    root_group_type: int
    trash: bool
    ancestor_trash: bool
    documents: list[dict[str, JSON]]
    subfolders: list[dict[str, JSON]]


@dataclass(frozen=True, slots=True)
class NoteHeaders:
    version: int | None
    author_id: int | None
    device_id: str | None = field(repr=False)


@dataclass(frozen=True, slots=True)
class Download:
    content: bytes = field(repr=False)
    revision: str | None = None
    next_page_key: str | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class Upload:
    filename: str
    content: bytes = field(repr=False)
    content_type: str = "application/octet-stream"


@dataclass(frozen=True, slots=True)
class AppToken:
    app_token: str = field(repr=False)
    expired_at: str
