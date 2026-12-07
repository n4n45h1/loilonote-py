"""Public resource interfaces."""

from .assignments import AssignmentRef, Assignments
from .courses import CourseRef, Courses
from .materials import (
    MaterialDocumentRef,
    MaterialFolderRef,
    Materials,
    MaterialSearchResults,
)
from .notes import NoteRef, Notes, NoteSearchHit

__all__ = [
    "AssignmentRef",
    "Assignments",
    "CourseRef",
    "Courses",
    "MaterialDocumentRef",
    "MaterialFolderRef",
    "MaterialSearchResults",
    "Materials",
    "NoteRef",
    "NoteSearchHit",
    "Notes",
]
