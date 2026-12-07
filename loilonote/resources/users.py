"""Users resource operations."""

from __future__ import annotations

from .._internal.client import APIClient
from ..models import Identifier, JSONValue


class Users:
    def __init__(self, api: APIClient) -> None:
        self._api = api

    def get(self, user_id: Identifier) -> JSONValue:
        """GET /users/{user_id}."""
        return self._api.get_user(user_id=user_id)
