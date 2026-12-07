"""Shared value objects for the SDK."""

from dataclasses import dataclass, field
from typing import TypeAlias, Union

Identifier: TypeAlias = int | str
JSONValue: TypeAlias = Union[
    None, bool, int, float, str, list["JSONValue"], dict[str, "JSONValue"]
]


@dataclass(frozen=True, slots=True)
class Editor:
    """Identity of the authenticated user, supplied once for note editing."""

    user_id: int
    display_name: str
    device_id: str = field(repr=False)

    def __post_init__(self) -> None:
        if type(self.user_id) is not int or self.user_id <= 0:
            raise ValueError("Editor user_id must be a positive integer")
        if not isinstance(self.display_name, str) or not self.display_name.strip():
            raise ValueError("Editor display_name must not be blank")
        if not isinstance(self.device_id, str) or not self.device_id.strip():
            raise ValueError("Editor device_id must not be blank")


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
