"""Public synchronous SDK client."""

from __future__ import annotations

from collections.abc import Mapping
from uuid import uuid4

import httpx

from ._internal.client import APIClient
from .auth import Session
from .models import Editor
from .resources import (
    Account,
    Assets,
    Assignments,
    Attendance,
    Courses,
    Documents,
    Groups,
    Materials,
    NoteGroups,
    Notes,
    Notifications,
    Quizzes,
    Screen,
    SharedNotes,
    Sharing,
    Subjects,
    Timeline,
    Users,
)


class LoiLoNote:
    """Authenticated resource client. Prefer use as a context manager."""

    def __init__(
        self,
        session: Session,
        *,
        editor: Editor | None = None,
        timeout: float = 15.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._initialize(
            APIClient(session, timeout=timeout, transport=transport), editor
        )

    def _initialize(self, api: APIClient, editor: Editor | None) -> None:
        if editor is None:
            session = api._session
            if session.user_id is not None and session.username is not None:
                editor = Editor(session.user_id, session.username, uuid4().hex)
        self._editor = editor
        self._api = api
        self.courses = Courses(api, editor=editor)
        self.users = Users(api)
        self.groups = Groups(api)
        self.subjects = Subjects(api)
        self.notes = Notes(api, editor=editor)
        self.shared_notes = SharedNotes(api)
        self.note_groups = NoteGroups(api)
        self.materials = Materials(api)
        self.documents = Documents(api)
        self.assets = Assets(api)
        self.timeline = Timeline(api)
        self.assignments = Assignments(api)
        self.screen = Screen(api)
        self.notifications = Notifications(api)
        self.account = Account(api)
        self.quizzes = Quizzes(api)
        self.attendance = Attendance(api)
        self.sharing = Sharing(api)

    @classmethod
    def _from_api(cls, api: APIClient, editor: Editor | None) -> LoiLoNote:
        client = cls.__new__(cls)
        client._initialize(api, editor)
        return client

    @classmethod
    def from_cookies(
        cls,
        cookies: str | Mapping[str, str] | list[dict[str, object]] | None = None,
        *,
        editor: Editor | None = None,
        timeout: float = 15.0,
        transport: httpx.BaseTransport | None = None,
    ) -> LoiLoNote:
        return cls._from_api(
            APIClient.from_cookies(cookies, timeout=timeout, transport=transport),
            editor,
        )

    @classmethod
    def from_browser(
        cls,
        cdp_url: str = "http://localhost:9222",
        *,
        editor: Editor | None = None,
        timeout: float = 15.0,
    ) -> LoiLoNote:
        return cls._from_api(APIClient.from_browser(cdp_url, timeout=timeout), editor)

    @classmethod
    def from_native_login(
        cls,
        school_id: str,
        user_id: str,
        password: str,
        *,
        editor: Editor | None = None,
        timeout: float = 15.0,
        transport: httpx.BaseTransport | None = None,
    ) -> LoiLoNote:
        return cls._from_api(
            APIClient.from_native_login(
                school_id, user_id, password, timeout=timeout, transport=transport
            ),
            editor,
        )

    def __enter__(self) -> LoiLoNote:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        self._api.close()
