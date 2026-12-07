"""Unofficial SDK for LoiLoNote School."""

from .auth import Session
from .client import LoiLoNote
from .exceptions import (
    APIError,
    AuthenticationError,
    ForbiddenError,
    LoiLoError,
    NoteConflictError,
    ProtocolError,
    RateLimitError,
    SessionExpiredError,
    TransportError,
    UnauthorizedError,
)
from .models import Download, Editor, Identifier, JSONValue, NoteHeaders, Upload
from .resources import (
    Assignment,
    Card,
    Course,
    MaterialDocument,
    MaterialFolder,
    MaterialSearchResults,
    Note,
    NoteSearchHit,
)

__all__ = [
    "APIError",
    "Assignment",
    "AuthenticationError",
    "Card",
    "Course",
    "Download",
    "Editor",
    "ForbiddenError",
    "Identifier",
    "JSONValue",
    "LoiLoError",
    "LoiLoNote",
    "MaterialDocument",
    "MaterialFolder",
    "MaterialSearchResults",
    "Note",
    "NoteConflictError",
    "NoteHeaders",
    "NoteSearchHit",
    "ProtocolError",
    "RateLimitError",
    "Session",
    "SessionExpiredError",
    "TransportError",
    "UnauthorizedError",
    "Upload",
]
