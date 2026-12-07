"""Quizzes resource operations."""

from __future__ import annotations

from .._internal.client import APIClient
from ..models import Identifier, JSONValue


class Quizzes:
    def __init__(self, api: APIClient) -> None:
        self._api = api

    def get_cover(self, quiz_id: Identifier) -> JSONValue:
        """GET /quiz/{quiz_id}/cover."""
        return self._api.get_quiz_cover(quiz_id=quiz_id)

    def create(self, *, preset: str) -> JSONValue:
        """POST /quiz."""
        return self._api.create_quiz(preset=preset)

    def merge(self, *, quiz_ids: list[Identifier], preset: str) -> JSONValue:
        """POST /quiz/merge."""
        return self._api.merge_quizzes(quizIds=quiz_ids, preset=preset)

    def fork(self, quiz_id: Identifier) -> JSONValue:
        """POST /quiz/{quiz_id}/fork."""
        return self._api.fork_quiz(quiz_id=quiz_id)
